"""Tests for the newer ig.py commands (account, audience, carousel, story, local upload,
refresh-token) and for dashboard.py, against a local mock of the Graph API.

Run from the repo root:  python -m unittest discover -s tests -v
No network and no real token are used.
"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "skills", "henri-gram", "scripts")
TOKEN = "EAAfaketoken456"
IG_TOKEN = "IGQfaketoken789"
USER = "17840000000000001"


def total(name, value):
    return {"name": name, "period": "day", "total_value": {"value": value}}


class Graph(BaseHTTPRequestHandler):
    calls = []
    port = 0
    fail_bulk_totals = False

    def log_message(self, *args):
        pass

    def _send(self, payload, status=200):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _q(self):
        return dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))

    def do_GET(self):
        path = self.path.split("?")[0]
        q = self._q()
        Graph.calls.append({"method": "GET", "path": path, "query": q, "auth": self.headers.get("Authorization")})
        if path == "/" + USER:
            return self._send({"id": USER, "username": "brand", "name": "Brand", "followers_count": 950,
                               "follows_count": 10, "media_count": 3, "profile_picture_url": "https://example.test/p.jpg"})
        if path == "/%s/insights" % USER:
            metric = q.get("metric", "")
            if metric == "follows_and_unfollows":
                return self._send({"data": [{"name": metric, "total_value": {"value": 12, "breakdowns": [
                    {"dimension_keys": ["follow_type"], "results": [
                        {"dimension_values": ["FOLLOWER"], "value": 15},
                        {"dimension_values": ["NON_FOLLOWER"], "value": 3}]}]}}]})
            if metric == "follower_demographics":
                b = q.get("breakdown")
                rows = {"country": [("US", 600), ("BR", 200)], "city": [("Miami, Florida", 300)],
                        "age": [("25-34", 500), ("18-24", 200)], "gender": [("M", 500), ("F", 400)]}[b]
                return self._send({"data": [{"name": metric, "total_value": {"breakdowns": [
                    {"dimension_keys": [b], "results": [{"dimension_values": [k], "value": v} for k, v in rows]}]}}]})
            if metric == "online_followers":
                return self._send({"data": [{"name": metric, "values": [{"value": {"0": 10, "19": 80}}]}]})
            if metric in ("reach", "follower_count") and "metric_type" not in q:
                since = int(q["since"])
                return self._send({"data": [{"name": metric, "values": [
                    {"value": 100 + i, "end_time": time.strftime("%Y-%m-%dT07:00:00+0000",
                                                                 time.gmtime(since + (i + 1) * 86400))}
                    for i in range(3)]}]})
            if q.get("metric_type") == "total_value":
                names = metric.split(",")
                if len(names) > 1 and Graph.fail_bulk_totals:
                    return self._send({"error": {"message": "metric views is not supported", "code": 100}}, 400)
                if names == ["views"] and Graph.fail_bulk_totals:
                    return self._send({"error": {"message": "metric views is not supported", "code": 100}}, 400)
                return self._send({"data": [total(n, 10) for n in names]})
            return self._send({"data": []})
        if path == "/%s/media" % USER:
            if q.get("after") == "c2":
                return self._send({"data": [self.media("m3", "IMAGE", "FEED")], "paging": {"cursors": {}}})
            return self._send({"data": [self.media("m1", "VIDEO", "REELS"), self.media("m2", "CAROUSEL_ALBUM", "FEED")],
                               "paging": {"cursors": {"after": "c2"}, "next": "https://graph.facebook.com/next"}})
        if path.endswith("/insights") and path.startswith("/m"):
            if q.get("metric", "").startswith("ig_reels"):
                return self._send({"data": [{"name": "ig_reels_avg_watch_time", "values": [{"value": 6400}]}]})
            if path == "/m3/insights" and "views" in q.get("metric", ""):
                return self._send({"error": {"message": "unsupported", "code": 100}}, 400)
            return self._send({"data": [{"name": n, "values": [{"value": 50}]} for n in q["metric"].split(",")]})
        if path.startswith("/container") or path.startswith("/child"):
            return self._send({"status_code": "FINISHED"})
        if path == "/media9":
            return self._send({"id": "media9", "permalink": "https://www.instagram.com/p/x", "media_product_type": "FEED"})
        if path == "/refresh_access_token":
            return self._send({"access_token": "IGQnewtoken", "token_type": "bearer", "expires_in": 5184000})
        return self._send({"data": []})

    def media(self, mid, mtype, product):
        return {"id": mid, "caption": "Post %s #tag #other" % mid, "media_type": mtype, "media_product_type": product,
                "permalink": "https://www.instagram.com/p/%s" % mid, "timestamp": time.strftime(
                    "%Y-%m-%dT%H:%M:%S+0000", time.gmtime(time.time() - 3 * 86400)), "like_count": 5, "comments_count": 1}

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        path = self.path.split("?")[0]
        try:
            body = json.loads(raw) if raw else None
        except ValueError:
            body = {"_bytes": len(raw)}
        Graph.calls.append({"method": "POST", "path": path, "body": body, "auth": self.headers.get("Authorization"),
                            "offset": self.headers.get("offset"), "file_size": self.headers.get("file_size")})
        if path == "/%s/media" % USER:
            if body.get("is_carousel_item"):
                n = sum(1 for c in Graph.calls if c["path"] == path and c["body"] and c["body"].get("is_carousel_item"))
                return self._send({"id": "child%d" % n})
            if body.get("upload_type") == "resumable":
                return self._send({"id": "container1", "uri": "http://127.0.0.1:%d/upload/container1" % Graph.port})
            return self._send({"id": "container1"})
        if path == "/%s/media_publish" % USER:
            return self._send({"id": "media9"})
        if path.startswith("/upload/"):
            return self._send({"success": True})
        return self._send({"error": {"message": "unknown " + path}}, 400)


class IgDashboardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Graph)
        Graph.port = cls.server.server_port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % Graph.port
        cls.tmp = tempfile.mkdtemp()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        Graph.calls = []
        Graph.fail_bulk_totals = False

    def env(self, token=TOKEN, extra=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("IG_", "HG_"))}
        env.update({"IG_ACCESS_TOKEN": token, "IG_USER_ID": USER, "IG_GRAPH_BASE_URL": self.base,
                    "HG_TOKEN_FILE": os.path.join(self.tmp, "hg", "tokens.json")})
        env.update(extra or {})
        return env

    def ig(self, *args, token=TOKEN, env_file=os.devnull):
        return subprocess.run([sys.executable, os.path.join(SCRIPTS, "ig.py"), "--env-file", env_file, *args],
                              capture_output=True, text=True, env=self.env(token))

    def assertClean(self, r):
        self.assertNotIn(TOKEN, r.stdout + r.stderr)
        self.assertNotIn(IG_TOKEN, r.stdout + r.stderr)

    # ---------------------------------------------------------------- reading

    def test_account_totals_daily_and_follows(self):
        r = self.ig("account", "--days", "7")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["totals"]["reach"], 10)
        self.assertEqual(out["totals"]["follows"], 15)
        self.assertEqual(out["totals"]["unfollows"], 3)
        self.assertEqual(len(out["daily_reach"]), 3)
        # end_time marks the end of the day, so the first point is the range's first day
        first = time.strftime("%Y-%m-%d", time.gmtime(int(Graph.calls[0]["query"]["since"])))
        self.assertEqual(out["daily_reach"][0]["date"], first)

    def test_account_falls_back_per_metric(self):
        Graph.fail_bulk_totals = True
        r = self.ig("account", "--days", "7")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["totals"]["reach"], 10)
        self.assertNotIn("views", out["totals"])
        self.assertTrue(any("views" in w for w in out["warnings"]))

    def test_90_day_range_is_split_into_30_day_windows(self):
        r = self.ig("account", "--days", "90")
        self.assertEqual(r.returncode, 0, r.stderr)
        windows = [c["query"] for c in Graph.calls if c["query"].get("metric") == "reach" and "metric_type" not in c["query"]]
        self.assertEqual(len(windows), 3)
        for q in windows:
            self.assertLessEqual(int(q["until"]) - int(q["since"]), 30 * 86400)

    def test_audience(self):
        r = self.ig("audience")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["followers"]["country"][0], {"key": "US", "value": 600})
        self.assertEqual(out["online_by_hour"]["19"], 80)

    # ---------------------------------------------------------------- writing

    def test_carousel_dry_run_then_publish(self):
        urls = ["https://cdn.example.test/1.png", "https://cdn.example.test/2.mp4"]
        r = self.ig("carousel", "--item-url", urls[0], "--item-url", urls[1], "--caption", "hi")
        self.assertTrue(json.loads(r.stdout)["dry_run"])
        self.assertEqual(Graph.calls, [])
        r = self.ig("carousel", "--item-url", urls[0], "--item-url", urls[1], "--caption", "hi", "--confirm")
        self.assertEqual(r.returncode, 0, r.stderr)
        posts = [c["body"] for c in Graph.calls if c["method"] == "POST" and c["path"].endswith("/media")]
        self.assertEqual(posts[0], {"image_url": urls[0], "is_carousel_item": True})
        self.assertEqual(posts[1], {"media_type": "VIDEO", "video_url": urls[1], "is_carousel_item": True})
        self.assertEqual(posts[2], {"media_type": "CAROUSEL", "children": "child1,child2", "caption": "hi"})
        self.assertTrue(json.loads(r.stdout)["published"])

    def test_carousel_needs_two_items(self):
        r = self.ig("carousel", "--item-url", "https://cdn.example.test/1.png")
        self.assertNotEqual(r.returncode, 0)

    def test_story(self):
        r = self.ig("story", "--image-url", "https://cdn.example.test/s.png", "--confirm")
        self.assertEqual(r.returncode, 0, r.stderr)
        create = next(c for c in Graph.calls if c["method"] == "POST" and c["path"].endswith("/media"))
        self.assertEqual(create["body"], {"media_type": "STORIES", "image_url": "https://cdn.example.test/s.png"})

    def test_local_reel_upload_with_facebook_login(self):
        video = os.path.join(self.tmp, "reel.mp4")
        with open(video, "wb") as f:
            f.write(b"\0" * 4096)
        r = self.ig("reel", "--video", video, "--caption", "local", "--confirm")
        self.assertEqual(r.returncode, 0, r.stderr)
        create = next(c for c in Graph.calls if c["method"] == "POST" and c["path"].endswith("/media"))
        self.assertEqual(create["body"]["upload_type"], "resumable")
        self.assertNotIn("video_url", create["body"])
        up = next(c for c in Graph.calls if c["path"].startswith("/upload/"))
        self.assertEqual(up["auth"], "OAuth " + TOKEN)
        self.assertEqual(up["file_size"], "4096")
        self.assertEqual(up["offset"], "0")
        self.assertClean(r)

    def test_local_reel_refused_with_instagram_login(self):
        video = os.path.join(self.tmp, "reel2.mp4")
        with open(video, "wb") as f:
            f.write(b"\0" * 10)
        r = self.ig("reel", "--video", video, token=IG_TOKEN)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Facebook Login", r.stderr)

    def test_refresh_token_rewrites_env_without_printing(self):
        env_file = os.path.join(self.tmp, "refresh.env")
        with open(env_file, "w") as f:
            f.write("# keep me\nIG_ACCESS_TOKEN=%s\nIG_USER_ID=%s\n" % (IG_TOKEN, USER))
        r = self.ig("refresh-token", token=IG_TOKEN, env_file=env_file)
        self.assertTrue(json.loads(r.stdout)["dry_run"])
        r = self.ig("refresh-token", "--confirm", token=IG_TOKEN, env_file=env_file)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("IGQnewtoken", r.stdout + r.stderr)
        self.assertClean(r)
        with open(env_file) as f:
            text = f.read()
        self.assertIn("IG_ACCESS_TOKEN=IGQnewtoken", text)
        self.assertIn("# keep me", text)
        self.assertIn("IG_TOKEN_EXPIRES_AT=", text)
        self.assertEqual(oct(os.stat(env_file).st_mode & 0o777), "0o600")

    # ---------------------------------------------------------------- dashboard

    def test_dashboard_data_shape(self):
        sys.path.insert(0, SCRIPTS)
        saved = dict(os.environ)
        os.environ.update(self.env())
        try:
            import importlib
            import ig
            importlib.reload(ig)
            data = ig.dashboard_data(ig.Client(), days=7, n=3)
        finally:
            os.environ.clear()
            os.environ.update(saved)
        self.assertEqual(data["account"]["username"], "brand")
        self.assertEqual([m["format"] for m in data["media"]], ["Reel", "Carousel", "Photo"])
        reel = data["media"][0]
        self.assertEqual(reel["reach"], 50)
        self.assertEqual(reel["avg_watch_ms"], 6400)
        photo = data["media"][2]
        self.assertEqual(photo["reach"], 50)  # fell back to the smaller metric list
        self.assertIsNone(photo["views"])
        self.assertEqual(data["audience"]["gender"][0]["key"], "M")
        json.dumps(data)

    def free_port(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    def test_dashboard_server_live_and_guarded(self):
        port = self.free_port()
        proc = subprocess.Popen([sys.executable, "-u", os.path.join(SCRIPTS, "dashboard.py"), "--env-file", os.devnull,
                                 "--no-browser", "--port", str(port)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, env=self.env())
        try:
            proc.stdout.readline()
            base = "http://127.0.0.1:%d" % port
            page = urllib.request.urlopen(base + "/").read().decode()
            self.assertIn('"mode": "live"', page)
            self.assertNotIn(TOKEN, page)
            data = json.loads(urllib.request.urlopen(base + "/api/data?days=7").read())
            self.assertEqual(data["account"]["username"], "brand")
            self.assertIn("previous", data)
            self.assertNotIn(TOKEN, json.dumps(data))
            again = json.loads(urllib.request.urlopen(base + "/api/data?days=7").read())
            self.assertTrue(again["cached"])
            snap = urllib.request.urlopen(base + "/export?days=7")
            self.assertIn("attachment", snap.headers["Content-Disposition"])
            body = snap.read().decode()
            self.assertIn('"mode": "snapshot"', body)
            self.assertNotIn(TOKEN, body)
            bad = urllib.request.Request(base + "/api/data", headers={"Host": "evil.example.com"})
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(bad)
            self.assertEqual(ctx.exception.code, 403)
        finally:
            proc.terminate()
            proc.communicate(timeout=10)

    def test_dashboard_export_demo(self):
        out = os.path.join(self.tmp, "demo.html")
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "dashboard.py"), "--env-file", os.devnull, "--demo",
                            "--export", out, "--days", "7"], capture_output=True, text=True, env=self.env())
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(out) as f:
            html = f.read()
        self.assertIn('"demo": true', html)
        self.assertNotIn("/*__BOOT__*/null", html)
        boot = html.split("const BOOT = ", 1)[1]
        self.assertNotIn("</script", boot.split(" || {", 1)[0])


if __name__ == "__main__":
    unittest.main()
