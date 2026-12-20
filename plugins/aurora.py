import math
import time

from stripserver_plugin import PIXEL_COUNT, send_frame


FPS = 30
CYCLE_SECONDS = 60
BRIGHTNESS = 96  # Maximum channel intensity, from 0 to 255.

positions = [i / (PIXEL_COUNT - 1) for i in range(PIXEL_COUNT)] if PIXEL_COUNT > 1 else [0.5]


def glow(position, center, width):
    distance = (position - center) / width
    return math.exp(-distance * distance)


def render_frame(elapsed):
    phase = math.tau * ((elapsed % CYCLE_SECONDS) / CYCLE_SECONDS)
    green_center = 0.44 + 0.23 * math.sin(phase)
    cyan_center = 0.62 + 0.16 * math.sin(phase + 0.8)
    violet_center = 0.75 + 0.13 * math.sin(phase - 1.2)
    green_width = 0.21 + 0.04 * math.sin(phase + 2)
    violet_strength = 0.68 + 0.28 * math.sin(2 * phase - 0.6)

    frame = []
    for position in positions:
        folds = 0.78 + 0.22 * math.cos(3 * math.tau * position - phase)
        green = glow(position, green_center, green_width) * folds
        cyan = glow(position, cyan_center, 0.17)
        violet = glow(position, violet_center, 0.14) * violet_strength

        frame.append([
            round(BRIGHTNESS * (0.01 + 0.02 * green + 0.35 * violet)),
            round(BRIGHTNESS * (0.02 + 0.68 * green + 0.25 * cyan + 0.03 * violet)),
            round(BRIGHTNESS * (0.04 + 0.16 * green + 0.36 * cyan + 0.44 * violet)),
        ])
    return frame


def main():
    started = time.monotonic()
    while True:
        frame_started = time.monotonic()
        send_frame(render_frame(frame_started - started))
        duration = time.monotonic() - frame_started
        time.sleep(max(0, 1 / FPS - duration))


if __name__ == "__main__":
    main()
