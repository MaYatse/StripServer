import socket


class UdpClient:
    def __init__(self, host, port=4210):
        self.address = (socket.gethostbyname(host), port)
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.settimeout(0.5)

    def send(self, data):
        self.udp.sendto(data, self.address)

    def close(self):
        self.udp.close()
