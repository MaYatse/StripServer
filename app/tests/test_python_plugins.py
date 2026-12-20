import io
import socket
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from stripserver import create_app


class PythonPluginTest(unittest.TestCase):
    headers = {"Authorization": "Bearer test-token"}
    active_url = "/api/plugins/active"

    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.receiver = self.enterContext(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
        self.receiver.bind(("127.0.0.1", 0))
        self.receiver.settimeout(4)
        self.directory = Path(directory)
        self.config = {
            "TESTING": True,
            "LED_HOST": "127.0.0.1",
            "LED_PORT": self.receiver.getsockname()[1],
            "PLUGIN_TOKEN": "test-token",
            "PLUGIN_DIR": self.directory,
        }
        self.app = create_app(self.config)
        self.manager = self.app.extensions["strip_plugins"]
        self.client = self.app.test_client()
        self.addCleanup(self.manager.stop)

    def upload(self, filename, source, *, replace_id=None):
        return self.client.open(
            "/api/plugins" if replace_id is None else f"/api/plugins/{replace_id}/file",
            method="POST" if replace_id is None else "PUT",
            data={"file": (io.BytesIO(source), filename)}, headers=self.headers,
        )

    def test_source_is_validated_and_loaded_after_restart(self):
        self.assertEqual(self.upload("../outside.py", b"pass").status_code, 400)
        self.assertEqual(self.upload("loop.py", b"while True\n    pass").status_code, 400)
        self.assertEqual(self.upload("rainbow.py", b"pass").status_code, 409)
        plugin = self.upload("loop.py", b"while True:\n    pass")
        self.assertEqual(plugin.status_code, 201)
        self.assertEqual(plugin.json["kind"], "python")
        restarted = create_app(self.config).test_client().get("/api/plugins").json
        self.assertIn(plugin.json, restarted["plugins"])

    def test_replace_and_delete_restart_or_stop_the_active_script(self):
        if self.manager.runtime is None:
            self.skipTest("Python sandbox is built in the Docker image")

        source = b"from stripserver_plugin import send_frame\nsend_frame([4, 5, 6])\nwhile True: pass\n"
        self.assertEqual(self.upload("loop.py", source).status_code, 201)
        self.assertEqual(self.client.put(self.active_url, json={"id": "loop"}, headers=self.headers).status_code, 200)
        self.assertEqual(self.receiver.recv(1024), bytes([4, 5, 6]))
        previous = self.manager._active.process

        invalid = self.upload("new-name.py", b"while True", replace_id="loop")
        self.assertEqual(invalid.status_code, 400)
        self.assertIsNone(previous.poll())
        self.assertEqual((self.directory / "plugin-loop.py").read_bytes(), source)

        new_source = source.replace(b"[4, 5, 6]", b"[7, 8, 9]")
        replaced = self.upload("new-name.py", new_source, replace_id="loop")
        self.assertEqual(replaced.status_code, 200)
        self.assertEqual(replaced.json["id"], "loop")
        self.assertNotEqual(previous.wait(timeout=2), 0)
        self.assertEqual(self.receiver.recv(1024), bytes([7, 8, 9]))
        self.assertEqual((self.directory / "plugin-loop.py").read_bytes(), new_source)

        process = self.manager._active.process
        self.assertEqual(self.client.delete("/api/plugins/loop/file", headers=self.headers).status_code, 204)
        self.assertNotEqual(process.wait(timeout=2), 0)
        self.assertIsNone(self.client.get("/api/plugins").json["active"])
        self.assertFalse((self.directory / "plugin-loop.py").exists())

    def test_switch_terminates_a_python_script_that_never_returns(self):
        if self.manager.runtime is None:
            self.skipTest("Python sandbox is built in the Docker image")

        secret = self.directory / "host-only.txt"
        secret.write_text("sentinel", encoding="utf-8")
        source = f"""
import colorsys
import os
import time
from stripserver_plugin import send_frame

assert os.getenv('PATH') is None
try:
    open({str(secret)!r}).close()
except OSError:
    pass
else:
    raise AssertionError('Host file was readable')

time.sleep(0.01)
send_frame([4, 5, 6])
while True:
    pass
""".encode()
        self.assertEqual(self.upload("loop.py", source).status_code, 201)
        response = self.client.put(self.active_url, json={"id": "loop"}, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.receiver.recv(1024), bytes([4, 5, 6]))
        process = self.manager._active.process

        response = self.client.put(self.active_url, json={"id": "rainbow"}, headers=self.headers)
        self.assertEqual(response.json["active"], "rainbow")
        self.assertEqual(self.receiver.recv(1024), bytes([26, 0, 0]))
        self.assertNotEqual(process.wait(timeout=2), 0)
