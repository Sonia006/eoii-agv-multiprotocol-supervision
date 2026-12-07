import argparse
import json
import socket

import paho.mqtt.client as mqtt
from asyncua.sync import Client

MQTT_TOPIC = "planta1/celda1/robots/telemetria"
OPCUA_URI = "urn:freeopcua:python:server"

class DataGatewayBridge:
    def __init__(self, udp_port=3000, tcp_port=5000, num_iter=360, mqtt_port=1883, opcua_port=4840):
        self.host = "127.0.0.1"
        self.udp_port = udp_port
        self.tcp_port = tcp_port
        self.num_iter = num_iter
        self.mqtt_port = mqtt_port
        self.opcua_port = opcua_port

        self.udp_sock = None
        self.tcp_sock = None
        self.tcp_reader = None
        self.mqtt_client = None
        self.opcua_client = None
        self.opcua_nodos = {}


    #UDP
    def _open_udp(self):
        self.udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp_sock.bind((self.host, self.udp_port))
        self.udp_sock.settimeout(1.0)


    #TCP
    def _connect_tcp(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2.0)
        try:
            sock.connect((self.host, self.tcp_port))
        except OSError:
            sock.close()
            print(f"[Bridge] TCP: no se pudo conectar al puerto {self.tcp_port}")
            self.tcp_sock = None
            self.tcp_reader = None
            return False

        self.tcp_sock = sock
        self.tcp_reader = sock.makefile("r", encoding="utf-8")
        print(f"[Bridge] TCP: conectado al servidor de control (puerto {self.tcp_port})")
        return True

    def _close_tcp(self):
        for objeto in (self.tcp_reader, self.tcp_sock):
            if objeto is not None:
                try:
                    objeto.close()
                except OSError:
                    pass
        self.tcp_reader = None
        self.tcp_sock = None

    #revisar el resultado de TCP y colocarlo en la trama
    def _ask_server_status(self, trama):
        #si no hay conexion con el TCP, probar otra vez, sino colocar como no evaluado
        if self.tcp_sock is None and not self._connect_tcp():
            return "SIN_EVALUAR"

        try:
            # mandar lo recibido por UDP al TCP para que lo evalue
            # el \n marca el final de la trama, para asi diferenciar del resto de tramas
            self.tcp_sock.sendall((json.dumps(trama) + "\n").encode("utf-8"))
            #recibe la respuesta del TCP
            linea = self.tcp_reader.readline()
            if not linea:
                raise ConnectionError("el servidor cerro la conexion")
            #descodificar lo recibido
            ack = json.loads(linea)

        except (OSError, ValueError):
            print(f"[Bridge] TCP: sin respuesta valida; se cierra la conexion")
            self._close_tcp()
            return "SIN_EVALUAR"

        #si ha habido un problema (NACK) indicar como no evaluado
        if ack.get("status") != "ACK":
            print(f"[Bridge] TCP: NACK recibido ({ack.get('reason')})")
            return "SIN_EVALUAR"

        #si ha ido todo bien, colocar el valor de server_status, sino colocar como no evaluado
        return ack.get("server_status", "SIN_EVALUAR")


    # MQTT
    def _connect_mqtt(self):
        #Abre la conexion MQTT con el broker
        client = mqtt.Client()

        try:
            client.connect(self.host, self.mqtt_port, 60)
            client.loop()
        except OSError:
            print(f"[Bridge] MQTT: no se pudo conectar al puerto {self.mqtt_port}")
            return False

        self.mqtt_client = client
        print(f"[Bridge] MQTT: conectado al broker (puerto {self.mqtt_port})")
        return True

    def _close_mqtt(self):
        if self.mqtt_client is not None:
            try:
                self.mqtt_client.disconnect()
            except OSError:
                pass
            self.mqtt_client = None

    def _publish_mqtt(self, trama):
        #Publica la trama (con server_status) en el topic
        if self.mqtt_client is None and not self._connect_mqtt():
            return

        info = self.mqtt_client.publish(MQTT_TOPIC, json.dumps(trama))
        #si el mensaje da error (!= 0) cerrar la conexion
        if info.rc != 0:
            print(f"[Bridge] MQTT: no se pudo publicar. Se cierra la conexion")
            self._close_mqtt()


    #OPC UA
    def _connect_opcua(self):
        #Abre la conexion con el servidor OPC UA y localiza los nodos de Robot1 (una sola vez)
        client = Client(f"opc.tcp://{self.host}:{self.opcua_port}/freeopcua/server/")

        try:
            client.connect()
            #preguntamos al servidor que indice tiene el namespace, en vez de suponer que vale 2
            idx = client.get_namespace_index(OPCUA_URI)
            nodos = {}
            for nombre in ("R1Pos_x", "R1Pos_y", "Bateria", "TempMotor", "Estado"):
                nodos[nombre] = client.nodes.objects.get_child([f"{idx}:Robot1", f"{idx}:{nombre}"])
        except Exception as e:
            #asyncua lanza varios tipos de error, por eso se captura Exception
            print(f"[Bridge] OPC UA: no se pudo conectar al puerto {self.opcua_port} ({e})")
            try:
                client.disconnect()
            except Exception:
                pass
            return False

        self.opcua_client = client
        self.opcua_nodos = nodos
        print(f"[Bridge] OPC UA: conectado al servidor (puerto {self.opcua_port})")
        return True

    def _close_opcua(self):
        if self.opcua_client is not None:
            try:
                self.opcua_client.disconnect()
            except Exception:
                pass
            self.opcua_client = None
            self.opcua_nodos = {}

    def _write_opcua(self, trama):
        """⑤ Escribe R1Pos_x, R1Pos_y, Bateria, TempMotor y Estado en Robot1."""
        #si no hay conexion con el servidor OPC UA, probar otra vez
        if self.opcua_client is None and not self._connect_opcua():
            return

        try:
            #float() para que el valor sea Double, igual que las variables del servidor
            self.opcua_nodos["R1Pos_x"].write_value(float(trama["pos_x"]))
            self.opcua_nodos["R1Pos_y"].write_value(float(trama["pos_y"]))
            self.opcua_nodos["Bateria"].write_value(float(trama["battery"]))
            self.opcua_nodos["TempMotor"].write_value(float(trama["temp_motor"]))
            self.opcua_nodos["Estado"].write_value(trama["server_status"])
        except Exception as e:
            print(f"[Bridge] OPC UA: no se pudo escribir ({e}). Se cierra la conexion")
            self._close_opcua()


    # flujo principal - despues de iniciar las conexiones
    def _process_datagram(self, datos):
        # descodificar lo recibido por UDP
        try:
            trama = json.loads(datos.decode("utf-8"))

        except ValueError:
            print(f"[Bridge] Datagrama descartado")
            return

        #  el servidor TCP decide el estado, el bridge solo lo añade a la trama
        trama["server_status"] = self._ask_server_status(trama)
        print(f"[Bridge] seq={trama.get('seq')} temp_motor={trama.get('temp_motor')} battery={trama.get('battery')} -> {trama['server_status']}")

        #publicar el resultado en mqtt y opc ua
        self._publish_mqtt(trama)
        self._write_opcua(trama)

    #principio del codigo
    def start_bridge(self):
        #abrimos las distintas conexiones
        try:
            self._open_udp()
        except OSError:
            print(f"[Bridge] No se puede escuchar en UDP {self.udp_port}")
            return

        print(f"[Bridge] Escuchando UDP en {self.host}:{self.udp_port}")
        self._connect_tcp()
        self._connect_mqtt()
        self._connect_opcua()

        #se cuentan los datos recibidos, revisando si supera el limite de iteraciones (o infinito = 0)
        recibidos = 0
        try:
            while self.num_iter == 0 or recibidos < self.num_iter:
                try:
                    #recibe los datos del UDP
                    datos, _origen = self.udp_sock.recvfrom(4096)
                except socket.timeout:
                    continue
                recibidos += 1
                self._process_datagram(datos)
        except KeyboardInterrupt:
            print("\n[Bridge] Detenido manualmente.")
        finally:
            self._close_tcp()
            self._close_mqtt()
            self._close_opcua()
            self.udp_sock.close()
            print(f"[Bridge] Fin: {recibidos} datagramas recibidos.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Pasarela de integración UDP -> TCP -> MQTT -> OPC UA (EOII)")
    parser.add_argument("--udp-port", type=int, default=3000, help="Puerto UDP de escucha")
    parser.add_argument("--tcp-port", type=int, default=5000, help="Puerto del servidor TCP de control")
    parser.add_argument("--mqtt-port", type=int, default=1883, help="Puerto del bróker MQTT")
    parser.add_argument("--opcua-port", type=int, default=4840, help="Puerto del servidor OPC UA")
    parser.add_argument("--num-iter", type=int, default=360, help="Datagramas a procesar (0 = sin fin)")
    args = parser.parse_args()

    bridge = DataGatewayBridge(
        udp_port=args.udp_port,
        tcp_port=args.tcp_port,
        num_iter=args.num_iter,
        mqtt_port=args.mqtt_port,
        opcua_port=args.opcua_port,
    )
    bridge.start_bridge()