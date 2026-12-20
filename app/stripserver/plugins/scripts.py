import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from subprocess import DEVNULL, PIPE, Popen
from tempfile import TemporaryFile

from .animation import encode_frame

MAX_SOURCE_BYTES = 256 * 1024
MAX_SCRIPT_FPS = 60


class PlaybackError(Exception):
    pass


class PythonRuntimeUnavailable(Exception):
    pass


@dataclass(frozen=True)
class PythonPlugin:
    id: str
    path: Path

    def metadata(self):
        return {"id": self.id, "name": self.id, "kind": "python"}


@dataclass(frozen=True)
class PythonRuntime:
    executable: str
    component: Path

    @classmethod
    def detect(cls, component):
        executable = shutil.which("wasmtime")
        if executable and component and Path(component).is_file():
            return cls(executable, Path(component).resolve())
        return None

    def start(self, path, pixel_count):
        try:
            with path.open("rb") as stored, TemporaryFile() as source:
                # Playback owns a snapshot, so the catalog file can be replaced during execution.
                data = stored.read(MAX_SOURCE_BYTES + 1)
                if len(data) > MAX_SOURCE_BYTES:
                    raise PlaybackError("Скрипт превышает допустимый размер.")
                source.write(data)
                source.seek(0)
                return Popen(
                    [self.executable, "run", "--allow-precompiled", "-W", "max-memory-size=67108864",
                     "-S", "inherit-env=n,inherit-network=n,tcp=n,udp=n,allow-ip-name-lookup=n",
                     str(self.component), str(pixel_count)],
                    stdin=source,
                    stdout=PIPE,
                    stderr=DEVNULL,
                )
        except OSError as error:
            raise PlaybackError("Не удалось запустить среду Python-плагинов.") from error


def script_frames(process, pixel_count):
    max_line = max(2048, 14 * pixel_count + 32)
    number = 0
    while True:
        line = process.stdout.readline(max_line + 1)
        if not line:
            code = process.poll()
            if code not in (0, None):
                raise PlaybackError(f"Процесс Python-плагина завершился с кодом {code}.")
            raise PlaybackError("Python-плагин завершился. Чтобы эффект продолжался, отправляйте кадры в цикле.")
        if len(line) > max_line or not line.endswith(b"\n"):
            raise PlaybackError("Python-плагин передал слишком длинную или неполную запись.")
        try:
            record = json.loads(line)
        except (ValueError, RecursionError) as error:
            raise PlaybackError("Python-плагин передал некорректную запись.") from error
        if not isinstance(record, dict):
            raise PlaybackError("Python-плагин передал некорректную запись.")
        message = record.get("error")
        if isinstance(message, str):
            raise PlaybackError(f"Ошибка Python-плагина: {message[:300]}")
        number += 1
        try:
            yield encode_frame(record.get("frame"), pixel_count, number)
        except ValueError as error:
            raise PlaybackError(str(error)) from error
