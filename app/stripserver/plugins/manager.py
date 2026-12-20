import json
import os
from dataclasses import dataclass, replace
from itertools import cycle
from pathlib import Path
from subprocess import Popen
from tempfile import NamedTemporaryFile
from threading import Condition, Thread
from time import monotonic

from ..udp import UdpClient
from .animation import Animation, parse_animation, rainbow, validate_plugin_id
from .scripts import (
    MAX_SCRIPT_FPS,
    MAX_SOURCE_BYTES,
    PlaybackError,
    PythonPlugin,
    PythonRuntimeUnavailable,
    script_frames,
)


class PluginConflict(Exception):
    pass


@dataclass
class Playback:
    plugin: Animation | PythonPlugin
    process: Popen | None = None


class PluginManager:
    def __init__(self, directory, host, port, pixel_count, logger, runtime=None):
        self.directory = directory
        self.host = host
        self.port = port
        self.pixel_count = pixel_count
        self.logger = logger
        self.runtime = runtime
        self._changed = Condition()
        self._active = None
        self._thread = None
        self._last_error = None
        self._builtin = rainbow()
        self._plugins = {self._builtin.id: self._builtin}
        self._load_uploads()

    def _load_uploads(self):
        for path in sorted(self.directory.glob("plugin-*")):
            try:
                if path.suffix == ".json":
                    plugin = parse_animation(json.loads(path.read_bytes()), self.pixel_count)
                elif path.suffix == ".py":
                    plugin = PythonPlugin(path.stem.removeprefix("plugin-"), path)
                    validate_plugin_id(plugin.id)
                    if path.stat().st_size > MAX_SOURCE_BYTES:
                        raise ValueError("Скрипт превышает допустимый размер")
                else:
                    continue
                if path.stem != f"plugin-{plugin.id}" or plugin.id in self._plugins:
                    raise ValueError("id файла не совпадает с именем файла или уже занят")
            except (OSError, ValueError, RecursionError) as error:
                self.logger.warning("Не удалось загрузить %s: %s", path.name, error)
                continue
            self._plugins[plugin.id] = plugin

    def upload(self, document, *, replace_id=None):
        animation = parse_animation(document, self.pixel_count)
        if replace_id is not None:
            validate_plugin_id(replace_id)
            animation = replace(animation, id=replace_id)
            document = dict(document, id=replace_id)
        data = json.dumps(document, separators=(",", ":")).encode()
        destination = self.directory / f"plugin-{animation.id}.json"
        return self._register(animation, destination, data, replacing=replace_id is not None)

    def upload_script(self, filename, data, *, replace_id=None):
        if not filename or not filename.endswith(".py"):
            raise ValueError("Выберите файл с расширением .py.")
        plugin_id = filename.removesuffix(".py") if replace_id is None else replace_id
        validate_plugin_id(plugin_id)
        if not 0 < len(data) <= MAX_SOURCE_BYTES:
            raise ValueError("Размер скрипта должен быть от 1 байта до 256 КиБ.")
        try:
            compile(data, "<plugin>", "exec")
        except SyntaxError as error:
            raise ValueError(f"Ошибка Python в строке {error.lineno}: {error.msg}.") from error

        path = self.directory / f"plugin-{plugin_id}.py"
        plugin = PythonPlugin(plugin_id, path)
        return self._register(plugin, path, data, replacing=replace_id is not None)

    def _register(self, plugin, destination, data, *, replacing):
        with self._changed:
            if replacing:
                previous = self._editable_plugin(plugin.id)
                if type(previous) is not type(plugin):
                    raise PluginConflict("Выберите файл того же формата, что у текущего плагина.")
            elif plugin.id in self._plugins:
                raise PluginConflict("Этот id уже занят. Укажите другой id.")
            self._save_upload(destination, data)
            self._plugins[plugin.id] = plugin
            if self._active is not None and self._active.plugin.id == plugin.id:
                self._replace(Playback(plugin))
            return self._metadata(plugin)

    def _editable_plugin(self, plugin_id):
        plugin = self._plugins[plugin_id]
        if plugin is self._builtin:
            raise PluginConflict("«Радуга» встроена в StripServer. Изменять можно загруженные плагины.")
        return plugin

    def _metadata(self, plugin):
        return {**plugin.metadata(), "editable": plugin is not self._builtin}

    def delete(self, plugin_id):
        with self._changed:
            plugin = self._editable_plugin(plugin_id)
            path = plugin.path if isinstance(plugin, PythonPlugin) else self.directory / f"plugin-{plugin.id}.json"
            path.unlink(missing_ok=True)
            del self._plugins[plugin_id]
            if self._active is not None and self._active.plugin is plugin:
                self._replace(None)

    def _save_upload(self, destination, data):
        self.directory.mkdir(parents=True, exist_ok=True)
        temporary_path = None
        try:
            with NamedTemporaryFile(mode="wb", dir=self.directory, delete=False) as file:
                temporary_path = Path(file.name)
                file.write(data)
            os.replace(temporary_path, destination)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def status(self):
        with self._changed:
            return {
                "plugins": [self._metadata(self._plugins[key]) for key in sorted(self._plugins)],
                "active": self._active.plugin.id if self._active is not None else None,
                "led_configured": bool(self.host),
                "pixel_count": self.pixel_count,
                "python_enabled": self.runtime is not None,
                "error": self._last_error,
            }

    def activate(self, plugin_id):
        with self._changed:
            plugin = self._plugins[plugin_id]
            if isinstance(plugin, PythonPlugin) and self.runtime is None:
                raise PythonRuntimeUnavailable("Запустите StripServer через Docker Compose для воспроизведения Python-плагинов.")
            if self._thread is None:
                thread = Thread(target=self._play, name="strip-udp", daemon=True)
                thread.start()
                self._thread = thread
            self._replace(Playback(plugin))

    def stop(self):
        with self._changed:
            self._replace(None)

    def _replace(self, playback, error=None):
        if self._active is not None and self._active.process is not None:
            self._active.process.kill()
        self._active = playback
        self._last_error = error
        self._changed.notify_all()

    def _play(self):
        client = None
        while True:
            with self._changed:
                playback = self._active
                if playback is None:
                    if client is not None:
                        client.close()
                    self._thread = None
                    return
            try:
                if client is None:
                    client = UdpClient(self.host, self.port)
                if isinstance(playback.plugin, PythonPlugin):
                    self._play_script(playback, client)
                else:
                    self._send_frames(playback, client, cycle(playback.plugin.frames), playback.plugin.fps)
            except PlaybackError as error:
                with self._changed:
                    if self._active is playback:
                        self._replace(None, str(error))
            except OSError:
                self.logger.exception("Не удалось отправить кадр по UDP")
                with self._changed:
                    if self._active is playback:
                        self._replace(None, "Ошибка отправки по UDP. Проверьте адрес и порт контроллера.")

    def _play_script(self, playback, client):
        with self._changed:
            if self._active is not playback:
                return
            process = self.runtime.start(playback.plugin.path, self.pixel_count)
            playback.process = process
        with process:
            try:
                self._send_frames(playback, client, script_frames(process, self.pixel_count), MAX_SCRIPT_FPS)
            finally:
                process.kill()

    def _send_frames(self, playback, client, frames, fps):
        interval = 1 / fps
        for frame in frames:
            with self._changed:
                if self._active is not playback:
                    return
                started = monotonic()
                client.send(frame)
                replaced = self._changed.wait_for(
                    lambda: self._active is not playback,
                    timeout=max(0, interval - (monotonic() - started)),
                )
                if replaced:
                    return
