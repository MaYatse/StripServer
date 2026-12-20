import socket
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

from stripserver import create_app
from stripserver.plugins.animation import rainbow


class UdpPlaybackTest(unittest.TestCase):
    def test_rainbow_uses_rgb_fill_packets(self):
        frames = rainbow().frames
        self.assertEqual(frames[0], bytes([26, 0, 0]))
        self.assertTrue(all(len(frame) == 3 for frame in frames))

    def test_packets_match_esp8266_firmware(self):
        with TemporaryDirectory() as directory, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
            receiver.bind(("127.0.0.1", 0))
            receiver.settimeout(1)
            app = create_app({
                "TESTING": True,
                "LED_HOST": "127.0.0.1",
                "LED_PORT": receiver.getsockname()[1],
                "LED_PIXELS": 256,
                "PLUGIN_TOKEN": "test-token",
                "PLUGIN_DIR": directory,
            })
            client = app.test_client()
            headers = {"Authorization": "Bearer test-token"}
            active_url = "/api/plugins/active"
            pixels = [[5, 6, 7]] + [[0, 0, 0]] * 254 + [[8, 9, 10]]
            animation = {"id": "test", "name": "Test", "fps": 10, "frames": [[2, 3, 4], pixels]}

            response = client.post("/api/plugins", json=animation, headers=headers)
            self.assertEqual(response.status_code, 201)
            try:
                response = client.put(active_url, json={"id": "test"}, headers=headers)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(receiver.recv(1024), bytes([2, 3, 4]))
                self.assertEqual(receiver.recv(1024), bytes([5, 6, 7]) + bytes(3 * 254) + bytes([8, 9, 10]))
            finally:
                client.delete(active_url, headers=headers)

    def test_manage_uploaded_json_preserves_id_and_persistence(self):
        with TemporaryDirectory() as directory:
            config = {"TESTING": True, "PLUGIN_DIR": directory, "PLUGIN_TOKEN": "test-token"}
            client = create_app(config).test_client()
            headers = {"Authorization": "Bearer test-token"}
            animation = {"id": "active", "name": "Old", "fps": 1, "frames": [[2, 3, 4]]}
            file_url = "/api/plugins/active/file"
            self.assertEqual(client.post("/api/plugins", json=animation, headers=headers).status_code, 201)
            self.assertEqual(client.delete(file_url).status_code, 401)
            self.assertEqual(client.delete("/api/plugins/rainbow/file", headers=headers).status_code, 409)

            replacement = dict(animation, id="new-name", name="New")
            with self.assertLogs(client.application.logger, level="ERROR"), patch(
                "stripserver.plugins.manager.os.replace", side_effect=PermissionError,
            ):
                self.assertEqual(client.put(file_url, json=replacement, headers=headers).status_code, 500)
            self.assertEqual(client.get("/api/plugins").json["plugins"][0]["name"], "Old")

            updated = client.put(file_url, json=replacement, headers=headers)
            self.assertEqual(updated.status_code, 200)
            self.assertEqual(updated.json["id"], "active")
            reloaded = create_app(config).test_client()
            self.assertIn(updated.json, reloaded.get("/api/plugins").json["plugins"])
            self.assertEqual(reloaded.delete(file_url, headers=headers).status_code, 204)
            self.assertEqual(reloaded.delete(file_url, headers=headers).status_code, 404)
            self.assertEqual(create_app(config).test_client().get("/api/plugins").json["plugins"][0]["id"], "rainbow")


if __name__ == "__main__":
    unittest.main()
