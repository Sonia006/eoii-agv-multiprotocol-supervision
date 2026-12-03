import argparse
import json
import socket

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

    def _ask_server_status(self, trama):
        if self.tcp_sock is None and not self._connect_tcp():
            return "SIN_EVALUAR"

        try:
            # json.dumps garantiza una sola línea; el \n marca el final de la trama
            self.tcp_sock.sendall((json.dumps(trama) + "\n").encode("utf-8"))
            #recibe la respuesta del TCP
            linea = self.tcp_reader.readline()
            if not linea:
                raise ConnectionError("el servidor cerró la conexión")
            ack = json.loads(linea)

        except (OSError, ValueError):
            print(f"[Bridge] TCP: sin respuesta válida; se cierra la conexión")
            self._close_tcp()
            return "SIN_EVALUAR"

        if ack.get("status") != "ACK":
            print(f"[Bridge] TCP: NACK recibido ({ack.get('reason')})")
            return "SIN_EVALUAR"

        return ack.get("server_status", "SIN_EVALUAR")

    # MQTT y OPC UA (pendiente)
    def _publish_mqtt(self, trama):
        """④ Publicará la trama (con server_status) en planta1/celda1/robots/telemetria."""
        pass

    def _write_opcua(self, trama):
        """⑤ Escribirá R1Pos_x, R1Pos_y, Bateria, TempMotor y Estado en Robot1."""
        pass

    # flujo principal
    def _process_datagram(self, datos):
        try:
            trama = json.loads(datos.decode("utf-8"))

        except ValueError:
            print(f"[Bridge] Datagrama descartado")
            return

        #  el servidor TCP decide el estado; el bridge solo lo añade a la trama
        trama["server_status"] = self._ask_server_status(trama)
        print(f"[Bridge] seq={trama.get('seq')} temp_motor={trama.get('temp_motor')} "
              f"battery={trama.get('battery')} -> {trama['server_status']}")

        self._publish_mqtt(trama)
        self._write_opcua(trama)

    def start_bridge(self):
        try:
            self._open_udp()
        except OSError:
            print(f"[Bridge] No se puede escuchar en UDP {self.udp_port}")
            return

        print(f"[Bridge] Escuchando UDP en {self.host}:{self.udp_port}")
        self._connect_tcp()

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