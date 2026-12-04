# Codigo cliente de opcua
from asyncua.sync import Client

def run_opcua_client(port=4840, num_iter=360):
    with Client ("opc.tcp://127.0.0.1:{port}/freeopcua/server/") as client:
        # Guardo/Miro todos los hijos (objetos y variables en modo lista) de la raiz en espacio_obj
        espacio_obj = client.nodes.root.get_children()
        print("Todos los hijos a partir de la raiz, son: ", espacio_obj)
                    
