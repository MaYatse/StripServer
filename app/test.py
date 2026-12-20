import argparse
import colorsys
import socket
import time


def stream_color(host):
    address = (host, 4210)
    frame_interval = 1 / 30
    sweep_seconds = 6

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        started = time.monotonic()
        while True:
            now = time.monotonic()
            phase = ((now - started) / sweep_seconds) % 2
            hue = 1 - abs(phase - 1)
            rgb = colorsys.hsv_to_rgb(hue, 1, 0.1)
            udp.sendto(bytes(round(channel * 255) for channel in rgb), address)
            time.sleep(max(0, frame_interval - (time.monotonic() - now)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Stream an RGB color sweep to the ESP8266.")
    parser.add_argument("host", help="IP address of the ESP8266")
    try:
        stream_color("192.168.31.137")
    except KeyboardInterrupt:
        pass
