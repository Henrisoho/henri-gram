"""Tests for scripts/ig.py against a local mock of the Graph API.

Run from the repo root:  python -m unittest discover -s tests -v
No network and no real token are used.
"""

import json
import os
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "skills", "henri-gram", "scripts", "ig.py")
TOKEN = "EAAfaketoken123"
USER = "17840000000000000"


class Mock(BaseHTTPRequestHandler):
    calls = []

    def log_message(self, *args):
        pass

    def _send(self, payload, status=200):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _record(self, body=None):
        Mock.calls.append({
            "method": self.command,
            "path": self.path,
            "auth": self.headers.get("Authorization"),
            "body": body,
        })

    def do_GET(self):
        self._record()
        path = self.path.split("?")[0]
        if path == "/" + USER:
            return self._send({"username": "testbrand", "followers_count": 950, "media_count": 12, "id": USER})
        if path == "/container1":
            return self._send({"status_code": "FINISHED", "id": "container1"})
        if path == "/media1":
            return self._send({"id": "media1", "permalink": "https://example.test/reel/1",
                               "media_product_type": "REELS", "is_shared_to_feed": False})
        if path.startswith("/badtoken"):
            return self._send({"error": {"message": "Invalid token " + TOKEN, "code": 190}}, 400)
        return self._send({"data": []})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        self._record(body)
        path = self.path.split("?")[0]
        if path == "/%s/media" % USER:
            return self._send({"id": "container1"})
        if path == "/%s/media_publish" % USER:
            return self._send({"id": "media1"})
        if path.endswith("/replies"):
            return self._send({"id": "reply1"})
        return self._send({"error": {"message": "unknown", "code": 1}}, 400)


class IgScriptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Mock)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        Mock.calls = []

    def run_script(self, *args, env_extra=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith("IG_")}
        env.update({"IG_ACCESS_TOKEN": TOKEN, "IG_USER_ID": USER, "IG_GRAPH_BASE_URL": self.base})
        env.update(env_extra or {})
        return subprocess.run([sys.executable, SCRIPT, "--env-file", os.devnull, *args],
                              capture_output=True, text=True, env=env)

    def test_check(self):
        result = self.run_script("check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["username"], "testbrand")
        self.assertEqual(Mock.calls[0]["auth"], "Bearer " + TOKEN)

    def test_reel_is_dry_run_without_confirm(self):
        result = self.run_script("reel", "--video-url", "https://cdn.example.test/a.mp4", "--caption", "hello")
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertTrue(plan["dry_run"])
        self.assertEqual(Mock.calls, [], "a dry run must not call the API")
        self.assertNotIn(TOKEN, result.stdout + result.stderr)

    def test_trial_reel_manual(self):
        result = self.run_script("reel", "--video-url", "https://cdn.example.test/a.mp4",
                                 "--caption", "hello", "--trial", "manual", "--confirm")
        self.assertEqual(result.returncode, 0, result.stderr)
        create = next(c for c in Mock.calls if c["method"] == "POST" and c["path"].endswith("/media"))
        self.assertEqual(create["body"]["media_type"], "REELS")
        self.assertEqual(create["body"]["trial_params"], {"graduation_strategy": "MANUAL"})
        self.assertNotIn("share_to_feed", create["body"])
        publish = next(c for c in Mock.calls if c["path"].endswith("/media_publish"))
        self.assertEqual(publish["body"], {"creation_id": "container1"})
        output = json.loads(result.stdout)
        self.assertTrue(output["published"])
        self.assertEqual(output["trial"], "MANUAL")

    def test_trial_reel_auto(self):
        result = self.run_script("reel", "--video-url", "https://cdn.example.test/a.mp4",
                                 "--trial", "auto", "--confirm")
        self.assertEqual(result.returncode, 0, result.stderr)
        create = next(c for c in Mock.calls if c["method"] == "POST" and c["path"].endswith("/media"))
        self.assertEqual(create["body"]["trial_params"], {"graduation_strategy": "SS_PERFORMANCE"})

    def test_normal_reel_shares_to_feed(self):
        result = self.run_script("reel", "--video-url", "https://cdn.example.test/a.mp4", "--confirm")
        self.assertEqual(result.returncode, 0, result.stderr)
        create = next(c for c in Mock.calls if c["method"] == "POST" and c["path"].endswith("/media"))
        self.assertNotIn("trial_params", create["body"])
        self.assertTrue(create["body"]["share_to_feed"])

    def test_rejects_non_https_video(self):
        result = self.run_script("reel", "--video-url", "/local/file.mp4", "--confirm")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(Mock.calls, [])

    def test_reply_needs_confirm(self):
        dry = self.run_script("reply", "--comment", "c1", "--text", "Thanks!")
        self.assertTrue(json.loads(dry.stdout)["dry_run"])
        self.assertEqual(Mock.calls, [])
        sent = self.run_script("reply", "--comment", "c1", "--text", "Thanks!", "--confirm")
        self.assertEqual(sent.returncode, 0, sent.stderr)
        self.assertEqual(Mock.calls[-1]["body"], {"message": "Thanks!"})

    def test_error_output_redacts_token(self):
        result = self.run_script("insights", "--media", "badtoken")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(TOKEN, result.stdout + result.stderr)

    def test_refuses_foreign_host(self):
        result = self.run_script("check", env_extra={"IG_GRAPH_BASE_URL": "https://evil.example.com"})
        self.assertNotEqual(result.returncode, 0)
        result = self.run_script("check", env_extra={"IG_GRAPH_BASE_URL": "", "IG_GRAPH_HOST": "evil.example.com"})
        self.assertNotEqual(result.returncode, 0)

    def test_missing_credentials(self):
        result = self.run_script("check", env_extra={"IG_ACCESS_TOKEN": ""})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("IG_ACCESS_TOKEN", result.stderr)


if __name__ == "__main__":
    unittest.main()
