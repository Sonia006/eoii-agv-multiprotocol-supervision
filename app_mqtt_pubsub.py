import argparse
import json
import threading
import time
from datetime import datetime

import paho.mqtt.client as mqtt

BROKER = "127.0.0.1"


def crear_cliente():
    return mqtt.Client()

#actuar como subscriptor - leer lo que llega del bridge y lo almacena en una lista
def run_mqtt_demo(broker=BROKER, port=1883, count=360, topic_base="planta1/celda1/robots"):
    #se suscribe a topic_base/+, espera count mensajes (0 = sin fin) y devuelve la lista de mensajes recibidos
    mensajes = []
    alarmas = []

    #descodificar el mensaje recibido con la trama
    def on_message(client, userdata, message):
        texto = message.payload.decode("utf-8")
        mensajes.append({"topic": message.topic, "payload": texto})

        try:
            trama = json.loads(texto)
            robot = trama["robot_id"]
            seq = trama["seq"]
            temp = trama["temp_motor"]
            bateria = trama["battery"]
            estado = trama["server_status"]
        except (ValueError, KeyError, TypeError):
            print(f"[MQTT] {message.topic} | mensaje no valido: {texto}")
            return

        print(f"[MQTT] {message.topic} | {robot} seq={seq} temp_motor={temp} battery={bateria} server_status={estado}")

        #se fia del server_status del tcp y las almacena en otra lista a parte
        if estado == "ALARM_HIGH_TEMP":
            alarmas.append(f"[ALARMA] {robot} seq={seq} {estado} temp_motor={temp} °C")
            print(alarmas[-1])
        elif estado == "ALARM_LOW_BATTERY":
            alarmas.append(f"[ALARMA] {robot} seq={seq} {estado} battery={bateria} %")
            print(alarmas[-1])

    #creamos cliente, registramos que pueda recibir mensajes, nos conectamos y subscribimos al topic
    client = crear_cliente()
    client.on_message = on_message
    try:
        client.connect(broker, port, 60)
    except OSError:
        print(f"[MQTT] No se pudo conectar al broker {broker}:{port}")
        return mensajes

    client.subscribe(f"{topic_base}/+")
    print(f"[MQTT] Monitor suscrito a {topic_base}/+ ({broker}:{port})")

    try:
        # sin hilos propios, loop() atiende la red y llama a on_message() dentro cada vez que llega un mensaje
        while count == 0 or len(mensajes) < count:
            if client.loop(timeout=1.0) != 0:
                print("[MQTT] Conexion con el broker perdida")
                break
    except KeyboardInterrupt:
        print("\n[MQTT] Monitor detenido manualmente.")
    finally:
        client.disconnect()
        #resumen del ciclo
        print(f"[MQTT] Fin: {len(mensajes)} mensajes recibidos, {len(alarmas)} alarmas.")

    return mensajes


#actuar como publicador (com muestras inventadas)
def run_mqtt_publisher(broker=BROKER, port=1883, count=360, topic_base="planta1/celda1/robots", period=0.5):
    #pruebas
    muestras = [
        {"battery": 85.0, "temp_motor": 35.0, "status": "MOVING", "server_status": "NORMAL"},
        {"battery": 70.0, "temp_motor": 43.5, "status": "MOVING", "server_status": "ALARM_HIGH_TEMP"},
        {"battery": 15.0, "temp_motor": 32.0, "status": "CHARGING", "server_status": "ALARM_LOW_BATTERY"},
    ]

    client = crear_cliente()
    try:
        client.connect(broker, port, 60)
    except OSError:
        print(f"[MQTT] No se pudo conectar al broker {broker}:{port}")
        return

    #asegurar que lee la conexion
    client.loop()

    #publicar la trama en un subtopic 
    topic = f"{topic_base}/telemetria"
    seq = 0
    try:
        while count == 0 or seq < count:
            time.sleep(period)
            seq += 1
            trama = {
                "robot_id": "ROBOT_AGV_01",
                "seq": seq,
                "timestamp": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                "pos_x": round(seq * 0.1, 2),
                "pos_y": round(seq * 0.05, 2),
                **muestras[(seq - 1) % len(muestras)],
            }

            client.publish(topic, json.dumps(trama))
            print(f"[MQTT] Publicado seq={seq} en {topic}")
    except KeyboardInterrupt:
        print("\n[MQTT] Publicador detenido manualmente.")
    finally:
        client.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Publicador y suscriptor MQTT (EOII)")
    parser.add_argument("--port", type=int, default=1883, help="Puerto del bróker MQTT")
    parser.add_argument("--mode", choices=["sub", "pub", "both"], default="both", help="sub = monitor, pub = publicador de prueba, both = los dos")
    parser.add_argument("--topic-base", default="planta1/celda1/robots", help="Topic base")
    parser.add_argument("--num-iter", type=int, default=360, help="Mensajes (0 = sin fin)")
    args = parser.parse_args()

    if args.mode == "sub":
        run_mqtt_demo(BROKER, args.port, args.num_iter, args.topic_base)
    elif args.mode == "pub":
        run_mqtt_publisher(BROKER, args.port, args.num_iter, args.topic_base)
    else:
        # el publicador va en un hilo, el monitor se queda en el hilo principal
        hilo = threading.Thread(target=run_mqtt_publisher, args=(BROKER, args.port, args.num_iter, args.topic_base), daemon=True)
        hilo.start()
        run_mqtt_demo(BROKER, args.port, args.num_iter, args.topic_base)
