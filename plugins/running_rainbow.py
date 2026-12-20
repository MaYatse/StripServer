import colorsys
import time 

from stripserver_plugin import PIXEL_COUNT, send_frame

def channel_up(channels):
    return [round(channel * 255) for channel in channels]

speed = 60  # Светодиодов в секунду
fps = 30
started = time.monotonic()

while True:
    frame_started = time.monotonic()
    offset = (frame_started - started) * speed

    frame = []
    for j in range(PIXEL_COUNT):
        hue = ((j + offset) % PIXEL_COUNT) / PIXEL_COUNT
        frame.append(channel_up(colorsys.hsv_to_rgb(hue, 1, 1)))

    send_frame(frame)

    frame_duration = time.monotonic() - frame_started
    time.sleep(max(0, 1 / fps - frame_duration))


