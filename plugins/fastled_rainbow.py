import time

from stripserver_plugin import PIXEL_COUNT, send_frame


FPS = 60
HUE_STEPS_PER_SECOND = 60
BRIGHTNESS = 50
COLOR_CORRECTION = (255, 176, 240)  # FastLED TypicalLEDStrip.


def rainbow_rgb(hue):
    # FastLED's default Rainbow palette at maximum saturation and value.
    section, step = divmod(hue, 32)
    third = step * 86 // 32
    two_thirds = step * 171 // 32
    colors = (
        (255 - third, third, 0),            # Red to orange
        (171, 85 + third, 0),               # Orange to yellow
        (171 - two_thirds, 170 + third, 0),  # Yellow to green
        (0, 255 - third, third),            # Green to aqua
        (0, 171 - two_thirds, 85 + two_thirds),
        (third, 0, 255 - third),            # Blue to purple
        (85 + third, 0, 171 - third),       # Purple to pink
        (170 + third, 0, 85 - third),       # Pink to red
    )
    return colors[section]


def build_palette():
    scales = [(channel + 1) * BRIGHTNESS // 256 for channel in COLOR_CORRECTION]
    palette = []
    for hue in range(256):
        rgb = rainbow_rgb(hue)
        palette.append([channel * (scale + 1) // 256 for channel, scale in zip(rgb, scales)])
    return palette


def render_frame(palette, elapsed):
    offset = int(elapsed * HUE_STEPS_PER_SECOND)
    return [palette[(index + offset) % 256] for index in range(PIXEL_COUNT)]


def main():
    palette = build_palette()
    started = time.monotonic()
    while True:
        frame_started = time.monotonic()
        send_frame(render_frame(palette, frame_started - started))
        duration = time.monotonic() - frame_started
        time.sleep(max(0, 1 / FPS - duration))


if __name__ == "__main__":
    main()
