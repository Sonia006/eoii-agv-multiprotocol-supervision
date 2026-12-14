import socket
import json
import random
import argparse
import time
from datetime import datetime

def run_udp_sensor(port=3000, iterations=360, scada_port=0, period=0.5):
    #crear socket UDP
    udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    #establecer dirección y puerto
    server_address = ("127.0.0.1", port)
    if (scada_port > 0):
        scada_address = ("127.0.0.1", scada_port)
    else:
        scada_address = None

    #variables iniciales del AGV (diccionario)
    trama = {
        "robot_id" : "ROBOT_AGV_01",
        "seq" : 1,
        "timestamp" : datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "pos_x" : 0.0,
        "pos_y" : 0.0,
        "battery" : 100.0,
        "temp_motor" : 32.0,
        "status" : "MOVING"
    }

    print(f"[Sensor UDP] Iniciando sensor UDP hacia 127.0.0.1:{port} (iteraciones={iterations})...")

    try:
        while iterations == 0 or trama["seq"] <= iterations:
            #secuencia simulacion
            #hay que cambiar el status?
            if trama["battery"] < 15.0:
                trama["status"] = "CHARGING"

            elif trama["battery"] >= 95.0 and trama["status"] == "CHARGING":
                trama["status"] = "MOVING" 

            #Dependiendo del status
            if trama["status"] == "CHARGING":
                trama["battery"] = min(100, trama["battery"] + 2.0)
                trama["temp_motor"] = round(trama["temp_motor"] - 0.3, 2)

            elif trama["status"] != "CHARGING":
                if trama["seq"] % 25 in (1,2,3):
                    trama["status"] = "IDLE"
                    trama["temp_motor"] = round(trama["temp_motor"] - random.uniform(0.1, 0.3), 2)   
                else:
                    trama["status"] = "MOVING"

            if trama["status"] == "MOVING":
                trama["pos_x"] = round(trama["pos_x"] + random.uniform(0.1, 0.5), 2)
                trama["pos_y"] = round(trama["pos_y"] + random.uniform(0.1, 0.3), 2)
                trama["battery"] = max(0.0, trama["battery"] - 0.5)
                trama["temp_motor"] = round(random.uniform(25.0, 50.0), 2)         

            #enviar
            payload = json.dumps(trama).encode("utf-8")
            udp_socket.sendto(payload, server_address)

            #enviar copia bruta si se pide
            if scada_address is not None:
                udp_socket.sendto(payload, scada_address)

            trama["timestamp"] = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

            print(f"[Sensor UDP] seq={trama['seq']} | {trama['status']} | bat={trama['battery']}% | temp={trama['temp_motor']}°C")

            #siguiente iteracion
            trama["seq"] += 1
            
            time.sleep(period)
    
    except KeyboardInterrupt:
        print("\n[Sensor UDP] detenido")
    finally:
        udp_socket.close()
        print("\n[Socket UDP] cerrado")

if __name__ == '__main__':
    #confiuracion argumentos linea de comandos
    parser = argparse.ArgumentParser(description="Sensor UDP del robot AGV (EOII)")
    parser.add_argument("--port", type=int, default=3000, help="Puerto UDP destino (por defecto: 3000)")
    parser.add_argument("--scada-port", type=int, default=0, help="Puerto UDP opcional para Ignition (0 = desactivado)")
    parser.add_argument("--num-iter", type=int, default=360, help="Número de datagramas a enviar (0 = sin fin)")
    parser.add_argument("--period", type=float, default=0.5, help="Periodo en segundos entre envíos (por defecto: 0.5)")

    args = parser.parse_args()

    run_udp_sensor(
        port=args.port,
        iterations=args.num_iter,
        scada_port=args.scada_port,
        period=args.period
    )