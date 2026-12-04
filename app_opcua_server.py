# Codigo servidor de opcua
from asyncua.sync import Server

def run_opcua_server(port=4840, runtime_sec=0):
    #Arrancamos el servidor TODO: mira como meter el puerto
    server = Server()
    server.set_endpoint("opc.tcp://127.0.0.1:{port}/freeopcua/server/")
    
    #Creamos el namespace TODO: mirar como es lo del uri, el de abajo es un ejemplo
    uri = "http://localhost/namespace" 
    idx = server.register_namespace(uri)

    #Iniciamos el servidor
    server.start()
    time.sleep(5) # Espera 5 segundos y empieza a meter objetos y variables
    
    #Cargamos los objetos y sus variables
    print("Empezando a crear los nodos")

    PlantaIndustrial = server.nodes.objects.add_object(idx, "PlantaIndustrial")
    Temperatura = PlantaIndustrial.add_variable(idx, "Temperatura", 20.0)

    Robot1 = server.nodes.objects.add_object(idx, "Robot1")
    R1Pos_x = Robot1.add_variable(idx, "R1Pos_x", 0.0)
    R1Pos_y = Robot1.add_variable(idx, "R1Pos_y", 0.0)
    Bateria = Robot1.add_variable(idx, "Bateria", 100.0)
    TempMotor = Robot1.add_variable(idx, "TempMotor", 20.0)
    Estado = Robot1.add_variable(idx, "Estado", "SIN_DATOS")

    # Hacemos que la variable sea de escritura por los clientes
    Temperatura.set_writable()
    R1Pos_x.set_writable()
    R1Pos_y.set_writable()
    Bateria.set_writable()
    TempMotor.set_writable()
    Estado.set_writable()
    
    print("Nodos creados")


if __name__ == "__main__":
    #confiuracion argumentos linea de comandos
    parser = argparse.ArgumentParser(description="Servidor OPCU del robot AGV (EOII)")
    parser.add_argument("--port", type=int, default=4840, help="Puerto OPCUA destino (por defecto: 4840)")
    parser.add_argument("--runtime", type=int, default=0, help=" (Segundos que el servidor esta activo (por defecto 0 = hasta Ctrl + C)")

    run_opcua_server(
        port=args.port,
        runtime_sec=args.runtime        
    )