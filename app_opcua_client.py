# Codigo cliente de opcua

from asyncua.sync import Client
import argparse
import time
import random


def run_opcua_client(port=4840, num_iter=360):

    estado_anterior = "SIN_DATOS"

    with Client (f"opc.tcp://127.0.0.1:{port}/freeopcua/server/") as client:

        # Escribe la temperatura ambiente simulada en PlantaIndustrial.Temperatura
        Temperatura = round(random.uniform(15.0, 25.0), 2)
        VariableTemperatura = client.nodes.root.get_child("0:Objects", "2:PlantaIndustrial", "2:Temperatura")
        VariableTemperatura.write_value(Temperatura)

        # Lee las cinco variables de Robot1 y las muestra en una línea
        VariableR1Pos_x = client.nodes.root.get_child("0:Objects", "2:Robot1", "2:R1Pos_x")
        VariableR1Pos_y = client.nodes.root.get_child("0:Objects", "2:Robot1", "2:R1Pos_y")
        VariableBateria = client.nodes.root.get_child("0:Objects", "2:Robot1", "2:Bateria")
        VariableTempMotor = client.nodes.root.get_child("0:Objects", "2:Robot1", "2:TempMotor")
        VariableEstado = client.nodes.root.get_child("0:Objects", "2:Robot1", "2:Estado")

        R1Pos_x = VariableR1Pos_x.read_value()
        R1Pos_y = VariableR1Pos_y.read_value()
        Bateria = VariableBateria.read_value()
        TempMotor = VariableTempMotor.read_value()
        Estado = VariableEstado.read_value()

        print(f"Estado Robot1: Posicion x - {R1Pos_x}, Posicion y - {R1Pos_y}, Bateria {Bateria}, Temperatura del motor - {TempMotor}, Estado {Estado}")

        # con Robot1.Estado, si es distinto del leído en el ciclo anterior escribe un aviso de cambio de estado
        if estado_anterior != Estado:
            print(f"Robot1: {estado_anterior} -> {Estado}")
            estado_anterior = Estado
            
        # Al terminar cierra la sesión (como esta el with cierra solo al terminar)
        # Guardo/Miro todos los hijos (objetos y variables en modo lista) de la raiz en espacio_obj y devuelvo la lista de leidos
        espacio_obj = client.nodes.root.get_children()
        print("Todos los hijos a partir de la raiz, son: ", espacio_obj)



if __name__ == "__main__":
    #confiuracion argumentos linea de comandos
    parser = argparse.ArgumentParser(description="Servidor OPCU del robot AGV (EOII)")
    parser.add_argument("--port", type=int, default=4840, help="Puerto OPCUA destino (por defecto: 4840)")
    parser.add_argument("--num-iter", type=int, default=360, help="Numero de datagramas a enviar (por defecto 360)")

    args = parser.parse_args()

    run_opcua_server(
        port=args.port,
        num_iter=args.num_iter    
    )
