import os
import socket
import threading

LISTEN_HOST = '0.0.0.0'
LISTEN_PORT = 5020
# Current PLC IP (see 'ip README.md'). Override per lab session, e.g.
#   export PLC_HOST=172.16.164.61    (IPv4 of the OpenPLC machine, from ipconfig)
PLC_HOST = os.environ.get('PLC_HOST', '172.16.164.61')
PLC_PORT = int(os.environ.get('PLC_PORT', '502'))

# Allow only Read Coils (1), Read Discrete Inputs (2), Read Holding Registers (3), and Read Input Registers (4)
ALLOWED_FUNCTIONS = {1, 2, 3, 4}

def handle_client(client_sock, addr):
    print(f"[+] Connection from {addr[0]}:{addr[1]}", flush=True)
    try:
        plc_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        plc_sock.connect((PLC_HOST, PLC_PORT))
        while True:
            data = client_sock.recv(1024)
            if not data:
                break
            # Modbus/TCP Function Code is located at byte index 7
            if len(data) >= 8:
                func_code = data[7]
                if func_code not in ALLOWED_FUNCTIONS:
                    print(f"[BLOCKED] Unauthorized Function Code {func_code} from {addr[0]}", flush=True)
                    # Return Modbus Exception Code 0x01 (Illegal Function)
                    exception_resp = data[:5] + b'\x03' + data[6:7] + bytes([func_code + 0x80, 0x01])
                    client_sock.sendall(exception_resp)
                    continue
            plc_sock.sendall(data)
            response = plc_sock.recv(1024)
            if response:
                client_sock.sendall(response)
    except Exception as e:
        print(f"[!] Error: {e}")
    finally:
        client_sock.close()

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind((LISTEN_HOST, LISTEN_PORT))
server.listen(5)
print(f"[*] Modbus Firewall/Proxy listening on {LISTEN_HOST}:{LISTEN_PORT} -> {PLC_HOST}:{PLC_PORT}", flush=True)

while True:
    conn, addr = server.accept()
    threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()
