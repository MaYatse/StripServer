import math
import time

from stripserver_plugin import send_frame


started = time.monotonic()
while True:
    phase = (time.monotonic() - started) * math.tau / 3
    level = round(24 + 20 * math.sin(phase))
    send_frame([0, level, level // 3])
    time.sleep(1 / 30)
