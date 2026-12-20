import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Создать плагин с бегущей точкой")
    parser.add_argument("--pixels", type=int, default=300)
    parser.add_argument("--output", type=Path, default=Path("running-pixel.json"))
    args = parser.parse_args()
    if args.pixels < 1:
        parser.error("--pixels должен быть положительным числом")

    frame_count = min(args.pixels, 60)
    frames = []
    for step in range(frame_count):
        frame = [[0, 0, 0]] * args.pixels
        frame[step * args.pixels // frame_count] = [0, 48, 20]
        frames.append(frame)

    plugin = {"id": "running-pixel", "name": "Бегущая точка", "fps": 30, "frames": frames}
    args.output.write_text(json.dumps(plugin, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
