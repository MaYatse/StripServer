import colorsys
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Animation:
    id: str
    name: str
    fps: int
    frames: tuple[bytes, ...]

    def metadata(self):
        return {"id": self.id, "name": self.name, "kind": "frames", "fps": self.fps, "frame_count": len(self.frames)}


def validate_plugin_id(plugin_id):
    if not isinstance(plugin_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,47}", plugin_id):
        raise ValueError("id должен содержать от 1 до 48 строчных латинских букв, цифр, дефисов или подчёркиваний и начинаться с буквы или цифры.")


def parse_animation(document, pixel_count):
    if not isinstance(document, dict) or document.keys() != {"id", "name", "fps", "frames"}:
        raise ValueError("В JSON нужны поля id, name, fps и frames.")

    plugin_id = document["id"]
    validate_plugin_id(plugin_id)

    name = document["name"]
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        raise ValueError("name должен содержать от 1 до 80 символов.")

    fps = document["fps"]
    if type(fps) is not int or not 1 <= fps <= 60:
        raise ValueError("fps должен быть целым числом от 1 до 60.")

    frames = document["frames"]
    if not isinstance(frames, list) or not 1 <= len(frames) <= 1800:
        raise ValueError("frames должен содержать от 1 до 1800 кадров.")

    return Animation(
        plugin_id,
        name.strip(),
        fps,
        tuple(encode_frame(frame, pixel_count, number) for number, frame in enumerate(frames, 1)),
    )


def is_color(value):
    return isinstance(value, list) and len(value) == 3 and all(
        type(channel) is int and 0 <= channel <= 255 for channel in value
    )


def encode_frame(frame, pixel_count, number):
    if is_color(frame):
        return bytes(frame)
    if isinstance(frame, list) and len(frame) == pixel_count and all(map(is_color, frame)):
        return b"".join(bytes(color) for color in frame)
    raise ValueError(
        f"Кадр {number}: укажите один RGB-цвет или {pixel_count} цветов, по одному на светодиод. "
        "Компоненты RGB должны быть целыми числами от 0 до 255."
    )


def rainbow():
    sweep_frames = 180
    frames = []
    for index in range(2 * sweep_frames):
        hue = 1 - abs(index / sweep_frames - 1)
        rgb = colorsys.hsv_to_rgb(hue, 1, 0.1)
        frames.append(bytes(round(channel * 255) for channel in rgb))
    return Animation("rainbow", "Радуга", 30, tuple(frames))
