# Codigo cliente de opcua
from asyncua.sync import Client
import argparse
import time
import random


def run_opcua_client(port=4840, num_iter=360):

    # Variable que guarda el estado anterior
    estado_anterior = "SIN_DATOS"
    uri = "urn:freeopcua:python:server"
    # Lista vacia de estados
    EstadosLista = []
    count = 0

    try:
        with Client (f"opc.tcp://127.0.0.1:{port}/freeopcua/server/") as client:

            # Preguntamos al servidor que indice le asigno a esa uri y guardamos en idx
            idx = client.get_namespace_index(uri)

            # Encontramos la variable de temperatura
            VariableTemperatura = client.nodes.objects.get_child([f"{idx}:PlantaIndustrial", f"{idx}:Temperatura"])

            # Encontramos las variables de Robot1
            VariableR1Pos_x = client.nodes.objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_x"])
            VariableR1Pos_y = client.nodes.objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_y"])
            VariableBateria = client.nodes.objects.get_child([f"{idx}:Robot1", f"{idx}:Bateria"])
            VariableTempMotor = client.nodes.objects.get_child([f"{idx}:Robot1", f"{idx}:TempMotor"])
            VariableEstado = client.nodes.objects.get_child([f"{idx}:Robot1", f"{idx}:Estado"])

            # Bucle para leer los valores o infinitas veces (0) o un numero de iteraciones (num_iter)
            while num_iter == 0 or num_iter > count:

                # (1) Escribe la temperatura ambiente simulada en PlantaIndustrial.Temperatura
                Temperatura = round(random.uniform(15.0, 25.0), 2)
                VariableTemperatura.write_value(Temperatura)

                # (2) Lee las cinco variables de Robot1 y las muestra en una línea
                R1Pos_x = VariableR1Pos_x.read_value()
                R1Pos_y = VariableR1Pos_y.read_value()
                Bateria = VariableBateria.read_value()
                TempMotor = VariableTempMotor.read_value()
                Estado = VariableEstado.read_value()

                # Si hay alarma se guarda se pone la palabra [ALARMA] al lado del estado 
                EstadoAlarma = ""
                if (Estado == "ALARM_HIGH_TEMP") or (Estado == "ALARM_LOW_BATTERY"):
                    EstadoAlarma = " [ALARMA]"
                print(f"[Cliente OPCUA]Estado Robot1: Posicion x - {R1Pos_x}, Posicion y - {R1Pos_y}, Bateria {Bateria}, Temperatura del motor - {TempMotor}, Estado {Estado}{EstadoAlarma}")

                # (3) Con Robot1.Estado, si es distinto del leído en el ciclo anterior escribe un aviso de cambio de estado
                if estado_anterior != Estado:
                    print(f"Robot1: {estado_anterior} -> {Estado}")
                    estado_anterior = Estado
                
                # Añado estado a la lista de estados
                EstadosLista.append(Estado)

                count += 1
                time.sleep(0.5)

    except KeyboardInterrupt:
        print("\n[Cliente OPCUA] detenido manualmente")
            
    # (4) Al terminar cierra la sesión (como esta el with cierra solo al terminar)
    # Devuelvo la lista de estados leidos
    return EstadosLista


if __name__ == "__main__":
    #confiuracion argumentos linea de comandos
    parser = argparse.ArgumentParser(description="Cliente OPCU del robot AGV (EOII)")
    parser.add_argument("--port", type=int, default=4840, help="Puerto OPCUA destino (por defecto: 4840)")
    parser.add_argument("--num-iter", type=int, default=360, help="Numero de ciclos (por defecto 360)")

    args = parser.parse_args()

    resultado = run_opcua_client(
        port=args.port,
        num_iter=args.num_iter    
    )

    print(f"Lista de estados: {resultado}")
