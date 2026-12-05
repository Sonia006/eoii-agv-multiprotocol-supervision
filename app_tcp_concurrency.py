import threading
import socket
import json
import argparse
import time
from datetime import datetime

def evaluate_status(trama):
    #cogemos los datos a revisar
    temperatura = float(trama["temp_motor"])
    bateria = float(trama["battery"])

    if temperatura > 40.0:
        return "ALARM_HIGH_TEMP"
    elif bateria < 20.0:
        return "ALARM_LOW_BATTERY"
    else:
        return "NORMAL"

class MultithreadedTCPApp:
    def __init__(self, port=5000, num_iter=360, process_delay=0.0):
        self.host = "127.0.0.1"
        self.port = port
        self.num_iter = num_iter
        self.running = False
        self.server_socket = None
        self.process_delay = process_delay

    #codigo principal
    def run_application(self):
        #definir el objeto
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen()
        self.server_socket.settimeout(3.0)
        self.running = True

        print(f"[TCP Server] Escuchando en {self.host}:{self.port}...")

        #establecer la conexion TCP
        try:
            while self.running:
                try:
                    conexion, direccion = self.server_socket.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break

                conexion.settimeout(None)

                #crear un hilo para evaluar las tramas mandadas por el bridge
                hilo_cliente = threading.Thread(target=self.client_handler_thread, args=(conexion, direccion), daemon=True)
                hilo_cliente.start()
        except KeyboardInterrupt:
            print("\n[TCP Server] Detenido manualmente.")
        finally: 
            self.running = False
            
            try:
                self.server_socket.close()
            except OSError:
                pass
    
            print("[TCP Server] Socket cerrado.")


    def client_handler_thread(self, conexion, direccion):
        print(f"[TCP Server] Cliente conectado desde {direccion}")
        tramas_atendidas = 0
        try:
            #separa cada linea por cada salto \n
            with conexion.makefile("r", encoding="utf-8") as lector:
                for linea in lector:
                    mensaje = linea.strip()   

                    if not mensaje:
                        continue

                    try:
                        #descodificar
                        trama = json.loads(mensaje) 

                        if self.process_delay > 0:
                            time.sleep(self.process_delay)

                        server_status = evaluate_status(trama)

                        #definir el mensaje con la evaluacion obtenida (ACK)
                        respuesta =  {
                            "status" : "ACK",
                            "robot_id" : trama.get("robot_id", "UNKNOWN"),
                            "seq" : trama.get("seq", 0),
                            "server_status" : server_status
                        }

                    #si algo ha ido mal, escribir mensaje NACK
                    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                        respuesta =  {
                            "status" : "NACK",
                            "reason" : "INVALID_JSON"
                        }

                    #enviar mensaje del resultado de la evaluacion
                    payload_respuesta = (json.dumps(respuesta) + "\n").encode("utf-8")
                    conexion.sendall(payload_respuesta)
                    print(f"[TCP Server] {direccion} -> {respuesta['status']} ({respuesta.get('server_status', respuesta.get('reason'))})")

                    tramas_atendidas += 1
                    if self.num_iter > 0 and tramas_atendidas >= self.num_iter:
                        break

        except (ConnectionResetError, BrokenPipeError, OSError):
            print(f"[TCP Server] Conexion perdida con {direccion}")
        finally:
            conexion.close()
            print(f"[TCP Server] Cliente desconectado: {direccion} ({tramas_atendidas} tramas)")


#PRUEBAS
def _cliente_prueba(client_id, port, num_iter):
    #Cliente TCP interno usado para prubeas de funcionamiento del propio codigo
    muestras = [
        {"battery": 85.0, "temp_motor": 35.0, "status": "MOVING"},
        {"battery": 70.0, "temp_motor": 43.5, "status": "MOVING"},
        {"battery": 15.0, "temp_motor": 32.0, "status": "CHARGING"},
    ]

    try:
        with socket.create_connection(("127.0.0.1", port), timeout=10.0) as sock:
            with sock.makefile("r", encoding="utf-8") as lector:
                for seq in range(1, num_iter + 1):
                    m = muestras[(seq - 1) % len(muestras)]
                    trama = {
                        "robot_id": f"ROBOT_TEST_{client_id:02d}",
                        "seq": seq,
                        "timestamp": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                        "pos_x": round(seq * 1.0, 2),
                        "pos_y": round(seq * 0.5, 2),
                        **m,
                    }

                    payload = (json.dumps(trama) + "\n").encode("utf-8")
                    sock.sendall(payload)

                    respuesta_linea = lector.readline().strip()
                    print(f"[Self-Test Cliente {client_id}] Recibido: {respuesta_linea}")
    except OSError as e:
        print(f"[Self-Test Cliente {client_id}] Error de conexión: {e}")


def run_self_test(port, num_iter, clients, process_delay):
    #Arranca el servidor y lanza N clientes concurrentes en paralelo
    iter_prueba = num_iter if num_iter > 0 else 3
    app = MultithreadedTCPApp(port=port, num_iter=iter_prueba, process_delay=process_delay)

    hilo_servidor = threading.Thread(target=app.run_application, daemon=True)
    hilo_servidor.start()
    time.sleep(0.3)

    inicio = time.monotonic()
    hilos_clientes = []
    for i in range(1, clients + 1):
        t = threading.Thread(target=_cliente_prueba, args=(i, port, iter_prueba))
        t.start()
        hilos_clientes.append(t)

    for t in hilos_clientes:
        t.join()

    duracion = time.monotonic() - inicio
    print(
        f"[Self-Test] Completado: {clients} cliente(s) x {iter_prueba} tramas "
        f"en {duracion:.2f} s"
    )

    app.running = False
    hilo_servidor.join(timeout=2.0)



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Servidor TCP concurrente de control (EOII)")
    parser.add_argument("--port", type=int, default=5000, help="Puerto TCP de escucha (por defecto: 5000)")
    parser.add_argument("--num-iter", type=int, default=360, help="Tramas por cliente (0 = sin fin)")
    parser.add_argument("--self-test", action="store_true", help="Lanza clientes internos de prueba")
    parser.add_argument("--clients", type=int, default=1, help="NUmero de clientes en --self-test")
    parser.add_argument("--process-delay", type=float, default=0.0,
        help="Retardo simulado por trama en segundos (para comprobar concurrencia)",
    )
    
    args = parser.parse_args()

    if args.self_test:
        run_self_test(
            port=args.port,
            num_iter=args.num_iter,
            clients=args.clients,
            process_delay=args.process_delay,
        )
    else:
        app = MultithreadedTCPApp(
            port=args.port,
            num_iter=args.num_iter,
            process_delay=args.process_delay,
        )
        app.run_application()
