"""Tests for tiktok.py, x.py, yt.py, auth token refresh and report.py against one local mock.

Run from the repo root:  python -m unittest discover -s tests -v
No network and no real token are used.
"""

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "skills", "henri-gram", "scripts")
TOKEN = "faketoken-abc-123"


class Mock(BaseHTTPRequestHandler):
    calls = []
    port = 0
    tiktok_status = "SEND_TO_USER_INBOX"

    def log_message(self, *args):
        pass

    def _send(self, payload, status=200, headers=None):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""

    def _record(self, raw):
        try:
            body = json.loads(raw) if raw else None
        except ValueError:
            body = {"_bytes": len(raw), "_ctype": self.headers.get("Content-Type"),
                    "_range": self.headers.get("Content-Range")}
        Mock.calls.append({"method": self.command, "path": self.path, "auth": self.headers.get("Authorization"),
                           "body": body})

    def do_GET(self):
        self._record(b"")
        p = self.path.split("?")[0]
        q = self.path
        if p == "/user/info/":
            return self._send({"data": {"user": {"display_name": "brand", "follower_count": 10}}, "error": {"code": "ok"}})
        if p == "/users/me":
            return self._send({"data": {"id": "42", "username": "brand"}})
        if p == "/users/42/tweets":
            return self._send({"data": [{"id": "t1", "text": "hello", "public_metrics": {
                "impression_count": 1000, "like_count": 10, "reply_count": 2, "retweet_count": 1, "quote_count": 0,
                "bookmark_count": 3}}]})
        if p == "/media/upload" and "STATUS" in q:
            return self._send({"data": {"id": "m1", "processing_info": {"state": "succeeded"}}})
        if p == "/channels":
            return self._send({"items": [{"id": "UC1", "snippet": {"title": "Brand"}, "statistics": {"subscriberCount": "5"},
                                          "contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]})
        if p == "/playlistItems":
            return self._send({"items": [{"contentDetails": {"videoId": "v1"}}]})
        if p == "/videos":
            return self._send({"items": [{"id": "v1", "snippet": {"title": "Long video", "publishedAt": "2026-11-01"},
                                          "status": {"privacyStatus": "private"}, "contentDetails": {"duration": "PT10M"},
                                          "statistics": {"viewCount": "500", "likeCount": "20", "commentCount": "4"}}]})
        return self._send({"data": []})

    def do_POST(self):
        raw = self._body()
        self._record(raw)
        p = self.path.split("?")[0]
        base = "http://127.0.0.1:%d" % Mock.port
        ok = {"code": "ok"}
        # OAuth refresh
        if p.startswith("/oauth/") and p.endswith("/token"):
            return self._send({"access_token": "refreshed-token", "expires_in": 3600, "refresh_token": "r2"})
        # TikTok
        if p == "/post/publish/creator_info/query/":
            return self._send({"data": {"creator_nickname": "brand", "privacy_level_options": ["SELF_ONLY"],
                                        "max_video_post_duration_sec": 600}, "error": ok})
        if p in ("/post/publish/inbox/video/init/", "/post/publish/video/init/"):
            return self._send({"data": {"publish_id": "p1", "upload_url": base + "/tt-upload"}, "error": ok})
        if p == "/post/publish/status/fetch/":
            return self._send({"data": {"status": Mock.tiktok_status}, "error": ok})
        if p == "/video/list/":
            return self._send({"data": {"videos": [{"id": "tv1", "title": "clip", "view_count": 300, "like_count": 30,
                                                    "comment_count": 3, "share_count": 6}]}, "error": ok})
        # X
        if p == "/media/upload/initialize":
            return self._send({"data": {"id": "m1"}})
        if p == "/media/upload/m1/append":
            return self._send({})
        if p == "/media/upload/m1/finalize":
            return self._send({"data": {"id": "m1", "processing_info": {"state": "pending", "check_after_secs": 0}}})
        if p == "/tweets":
            n = sum(1 for c in Mock.calls if c["path"] == "/tweets")
            return self._send({"data": {"id": "t%d" % n}})
        # YouTube
        if p == "/upload/videos":
            return self._send({}, headers={"Location": base + "/yt-session"})
        if p == "/upload/thumbnails/set":
            return self._send({"items": [{"default": {}}]})
        if p == "/upload/captions":
            return self._send({"id": "cap1"})
        if p == "/comments":
            return self._send({"id": "reply1"})
        return self._send({"error": {"message": "unknown " + p}}, 400)

    def do_PUT(self):
        raw = self._body()
        self._record(raw)
        p = self.path.split("?")[0]
        if p == "/tt-upload":
            return self._send({}, 201)
        if p == "/yt-session":
            return self._send({"id": "v1", "status": {"privacyStatus": "private"}}, 200)
        return self._send({"error": {"message": "unknown"}}, 400)


class PlatformTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Mock)
        Mock.port = cls.server.server_port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % Mock.port
        cls.tmp = tempfile.mkdtemp()
        cls.video = os.path.join(cls.tmp, "reel.mp4")
        with open(cls.video, "wb") as f:
            f.write(b"\0" * 300000)
        cls.image = os.path.join(cls.tmp, "thumb.png")
        with open(cls.image, "wb") as f:
            f.write(b"\x89PNG" + b"\0" * 1000)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        Mock.calls = []
        Mock.tiktok_status = "SEND_TO_USER_INBOX"

    def run_script(self, script, *args, env_extra=None, token=True):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("IG_", "TIKTOK_", "X_", "YT_", "HG_"))}
        env.update({"HG_TEST_BASE_URL": self.base, "HG_TOKEN_FILE": os.path.join(self.tmp, "none.json")})
        if token:
            env.update({"TIKTOK_ACCESS_TOKEN": TOKEN, "X_ACCESS_TOKEN": TOKEN, "YT_ACCESS_TOKEN": TOKEN})
        env.update(env_extra or {})
        return subprocess.run([sys.executable, os.path.join(SCRIPTS, script), "--env-file", os.devnull, *args],
                              capture_output=True, text=True, env=env)

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def assertClean(self, result):
        self.assertNotIn(TOKEN, result.stdout + result.stderr)

    # ---------------------------------------------------------------- TikTok

    def test_tiktok_dry_run_sends_nothing(self):
        r = self.run_script("tiktok.py", "upload", "--video", self.video)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(json.loads(r.stdout)["dry_run"])
        self.assertEqual(Mock.calls, [])
        self.assertClean(r)

    def test_tiktok_inbox_upload(self):
        r = self.run_script("tiktok.py", "upload", "--video", self.video, "--confirm")
        self.assertEqual(r.returncode, 0, r.stderr)
        init = next(c for c in Mock.calls if c["path"] == "/post/publish/inbox/video/init/")
        src = init["body"]["source_info"]
        self.assertEqual(src, {"source": "FILE_UPLOAD", "video_size": 300000, "chunk_size": 300000,
                               "total_chunk_count": 1})
        put = next(c for c in Mock.calls if c["method"] == "PUT")
        self.assertIsNone(put["auth"], "the pre-signed upload URL must not get the token")
        self.assertEqual(put["body"]["_range"], "bytes 0-299999/300000")
        self.assertEqual(json.loads(r.stdout)["status"], "SEND_TO_USER_INBOX")

    def test_tiktok_direct_checks_privacy_options(self):
        r = self.run_script("tiktok.py", "upload", "--video", self.video, "--mode", "direct",
                            "--title", "hi", "--privacy", "PUBLIC_TO_EVERYONE")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("SELF_ONLY", r.stderr)

    def test_tiktok_direct_post(self):
        Mock.tiktok_status = "PUBLISH_COMPLETE"
        r = self.run_script("tiktok.py", "upload", "--video", self.video, "--mode", "direct",
                            "--title", "hi #test", "--ai-generated", "--confirm")
        self.assertEqual(r.returncode, 0, r.stderr)
        init = next(c for c in Mock.calls if c["path"] == "/post/publish/video/init/")
        info = init["body"]["post_info"]
        self.assertEqual(info["privacy_level"], "SELF_ONLY")
        self.assertTrue(info["is_aigc"])

    def test_tiktok_chunk_plan(self):
        sys.path.insert(0, SCRIPTS)
        import tiktok
        self.assertEqual(tiktok.chunk_plan(1000), (1000, 1))
        size = 150 * 1024 * 1024
        chunk, count = tiktok.chunk_plan(size)
        self.assertEqual(chunk, 10 * 1024 * 1024)
        self.assertEqual(count, 15)

    # ---------------------------------------------------------------- X

    def test_x_dry_run_shows_cost(self):
        r = self.run_script("x.py", "post", "--text", "read this https://example.com")
        self.assertEqual(r.returncode, 0, r.stderr)
        plan = json.loads(r.stdout)
        self.assertTrue(plan["dry_run"])
        self.assertEqual(plan["estimated_cost_usd"], 0.2)
        self.assertEqual(Mock.calls, [])

    def test_x_rejects_long_post(self):
        r = self.run_script("x.py", "post", "--text", "a" * 281)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("280", r.stderr)

    def test_x_post_with_video(self):
        r = self.run_script("x.py", "post", "--text", "new reel", "--media", self.video, "--confirm")
        self.assertEqual(r.returncode, 0, r.stderr)
        init = next(c for c in Mock.calls if c["path"] == "/media/upload/initialize")
        self.assertEqual(init["body"]["media_category"], "tweet_video")
        post = next(c for c in Mock.calls if c["path"] == "/tweets")
        self.assertEqual(post["body"], {"text": "new reel", "media": {"media_ids": ["m1"]}})
        self.assertEqual(post["auth"], "Bearer " + TOKEN)

    def test_x_thread_chains_replies(self):
        path = self.write("thread.md", "First post\n---\nSecond post\n![](thumb.png)\n---\nThird post\n")
        r = self.run_script("x.py", "thread", "--file", path, "--confirm")
        self.assertEqual(r.returncode, 0, r.stderr)
        posts = [c["body"] for c in Mock.calls if c["path"] == "/tweets"]
        self.assertEqual(len(posts), 3)
        self.assertNotIn("reply", posts[0])
        self.assertEqual(posts[1]["reply"], {"in_reply_to_tweet_id": "t1"})
        self.assertEqual(posts[1]["media"], {"media_ids": ["m1"]})
        self.assertEqual(posts[2]["reply"], {"in_reply_to_tweet_id": "t2"})

    def test_x_budget_cap_blocks_and_ledger_records(self):
        store = os.path.join(self.tmp, "budget", "tokens.json")
        env = {"HG_TOKEN_FILE": store}
        r = self.run_script("x.py", "post", "--text", "hi", env_extra=dict(env, X_MONTHLY_BUDGET_USD="0.01"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("budget", r.stderr)
        r = self.run_script("x.py", "post", "--text", "hi", "--confirm", env_extra=dict(env, X_MONTHLY_BUDGET_USD="1"))
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.tmp, "budget", "x-spend.json")) as f:
            month = list(json.load(f).values())[0]
        self.assertEqual(month["usd"], 0.015)

    # ---------------------------------------------------------------- queue

    def test_queue_needs_approval_then_publishes_when_due(self):
        store = os.path.join(self.tmp, "q", "tokens.json")
        env = {"HG_TOKEN_FILE": store, "TIKTOK_ACCESS_TOKEN": TOKEN}
        r = self.run_script("postqueue.py", "add", "--at", "2026-12-01T09:00Z", "--",
                            "tiktok.py", "upload", "--video", self.video, env_extra=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("would_queue", json.loads(r.stdout))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "q", "queue.json")))
        r = self.run_script("postqueue.py", "add", "--at", "2026-12-01T09:00Z", "--approve", "--",
                            "tiktok.py", "upload", "--video", self.video, env_extra=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        Mock.calls = []
        r = self.run_script("postqueue.py", "run-due", "--now", "2026-11-30T00:00Z", env_extra=env)
        self.assertEqual(json.loads(r.stdout)["ran"], [])
        self.assertEqual(Mock.calls, [])
        r = self.run_script("postqueue.py", "run-due", "--now", "2026-12-01T10:00Z", env_extra=env)
        ran = json.loads(r.stdout)["ran"]
        self.assertEqual(ran[0]["status"], "done", r.stdout + r.stderr)
        self.assertTrue(any(c["path"] == "/post/publish/inbox/video/init/" for c in Mock.calls))

    def test_queue_skips_changed_files_and_rejects_other_commands(self):
        store = os.path.join(self.tmp, "q2", "tokens.json")
        env = {"HG_TOKEN_FILE": store}
        video = os.path.join(self.tmp, "q2.mp4")
        with open(video, "wb") as f:
            f.write(b"\0" * 1000)
        r = self.run_script("postqueue.py", "add", "--at", "2026-12-01T09:00Z", "--approve", "--",
                            "tiktok.py", "upload", "--video", video, env_extra=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(video, "ab") as f:
            f.write(b"tampered")
        Mock.calls = []
        r = self.run_script("postqueue.py", "run-due", "--now", "2026-12-02T00:00Z", env_extra=env)
        self.assertEqual(json.loads(r.stdout)["ran"][0]["status"], "skipped")
        self.assertEqual(Mock.calls, [])
        r = self.run_script("postqueue.py", "add", "--at", "2026-12-01T09:00Z", "--", "rm", "-rf", "/", env_extra=env)
        self.assertNotEqual(r.returncode, 0)
        r = self.run_script("postqueue.py", "add", "--at", "2026-12-01T09:00Z", "--", "x.py", "post",
                            "--text", "hi", "--confirm", env_extra=env)
        self.assertNotEqual(r.returncode, 0)

    def test_caption_formatting(self):
        sys.path.insert(0, SCRIPTS)
        import transcribe
        words = [{"word": " Hello", "start": 0.0, "end": 0.4}, {"word": " world.", "start": 0.5, "end": 0.9},
                 {"word": " Next", "start": 2.0, "end": 2.3}, {"word": " line", "start": 2.3, "end": 2.6}]
        lines = transcribe.caption_lines(words, max_words=6)
        self.assertEqual([l["text"] for l in lines], ["Hello world.", "Next line"])
        srt = transcribe.to_srt(lines)
        self.assertIn("00:00:00,000 --> 00:00:00,900", srt)
        self.assertTrue(transcribe.to_vtt(lines).startswith("WEBVTT"))
        self.assertEqual(transcribe.gaps(words, 0.6)[0]["seconds"], 1.1)

    # ---------------------------------------------------------------- YouTube

    def test_yt_dry_run_and_chapter_rules(self):
        bad = self.write("bad.txt", "0:05 Intro\n1:00 Part\n2:00 End\n")
        r = self.run_script("yt.py", "upload", "--video", self.video, "--title", "T", "--chapters-file", bad)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("0:00", r.stderr)
        good = self.write("good.txt", "0:00 Intro\n1:00 Part one\n5:30 Part two\n")
        r = self.run_script("yt.py", "upload", "--video", self.video, "--title", "T", "--chapters-file", good)
        self.assertEqual(r.returncode, 0, r.stderr)
        plan = json.loads(r.stdout)
        self.assertTrue(plan["dry_run"])
        self.assertIn("5:30 Part two", plan["metadata"]["snippet"]["description"])
        self.assertEqual(plan["metadata"]["status"]["privacyStatus"], "private")
        self.assertEqual(Mock.calls, [])

    def test_yt_upload_with_thumbnail_and_captions(self):
        srt = self.write("c.srt", "1\n00:00:00,000 --> 00:00:02,000\nHello\n")
        r = self.run_script("yt.py", "upload", "--video", self.video, "--title", "Long video",
                            "--description", "About it", "--thumbnail", self.image, "--captions", srt, "--confirm")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["id"], "v1")
        self.assertEqual(out["thumbnail"], "set")
        self.assertEqual(out["captions"], "uploaded")
        start = next(c for c in Mock.calls if c["path"].startswith("/upload/videos"))
        self.assertIn("uploadType=resumable", start["path"])
        self.assertEqual(start["body"]["status"]["privacyStatus"], "private")
        self.assertClean(r)

    def test_yt_short_adds_tag_and_schedule_needs_private(self):
        r = self.run_script("yt.py", "upload", "--video", self.video, "--title", "Quick tip", "--short")
        self.assertIn("#Shorts", json.loads(r.stdout)["metadata"]["snippet"]["description"])
        r = self.run_script("yt.py", "upload", "--video", self.video, "--title", "T", "--privacy", "public",
                            "--publish-at", "2026-12-01T15:00:00Z")
        self.assertNotEqual(r.returncode, 0)

    def test_yt_reply_needs_confirm(self):
        r = self.run_script("yt.py", "reply", "--comment", "c1", "--text", "Thanks!")
        self.assertTrue(json.loads(r.stdout)["dry_run"])
        self.assertEqual(Mock.calls, [])

    # ---------------------------------------------------------------- auth and safety

    def test_missing_connection_is_clear(self):
        r = self.run_script("x.py", "check", token=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("auth.py x", r.stderr)

    def test_expired_token_refreshes(self):
        store = os.path.join(self.tmp, "tokens.json")
        with open(store, "w") as f:
            json.dump({"youtube": {"access_token": "old", "refresh_token": "r1", "expires_at": int(time.time()) - 10}}, f)
        r = self.run_script("yt.py", "check", token=False,
                            env_extra={"HG_TOKEN_FILE": store, "YT_CLIENT_ID": "id", "YT_CLIENT_SECRET": "s"})
        self.assertEqual(r.returncode, 0, r.stderr)
        refresh = next(c for c in Mock.calls if c["path"] == "/oauth/youtube/token")
        self.assertIsNone(refresh["auth"])
        check = next(c for c in Mock.calls if c["path"].startswith("/channels"))
        self.assertEqual(check["auth"], "Bearer refreshed-token")
        with open(store) as f:
            saved = json.load(f)["youtube"]
        self.assertEqual(saved["refresh_token"], "r2")
        self.assertEqual(oct(os.stat(store).st_mode & 0o777), "0o600")

    def test_auth_links_use_pkce(self):
        sys.path.insert(0, SCRIPTS)
        import auth
        verifier, challenge = auth.pkce_pair("hex")
        self.assertEqual(len(challenge), 64)
        int(challenge, 16)  # hex for TikTok
        _, b64 = auth.pkce_pair("base64url")
        self.assertNotIn("=", b64)
        os.environ["TIKTOK_CLIENT_KEY"] = "ck"
        try:
            url = auth.authorize_url("tiktok", "http://127.0.0.1:8765/callback", "st", challenge)
        finally:
            del os.environ["TIKTOK_CLIENT_KEY"]
        self.assertIn("client_key=ck", url)
        self.assertIn("code_challenge_method=S256", url)
        self.assertIn("video.upload", url)

    def test_auth_browser_flow_end_to_end(self):
        import socket
        import urllib.parse
        import urllib.request
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        store = os.path.join(self.tmp, "auth", "tokens.json")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("TIKTOK_", "HG_"))}
        env.update({"HG_TEST_BASE_URL": self.base, "HG_TOKEN_FILE": store,
                    "TIKTOK_CLIENT_KEY": "ck", "TIKTOK_CLIENT_SECRET": "cs"})
        proc = subprocess.Popen([sys.executable, "-u", os.path.join(SCRIPTS, "auth.py"), "--env-file", os.devnull,
                                 "tiktok", "--port", str(port), "--no-browser"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        link = None
        for _ in range(20):
            line = proc.stdout.readline()
            if line.strip().startswith("https://www.tiktok.com/"):
                link = line.strip()
                break
        self.assertIsNotNone(link)
        state = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(link).query))["state"]
        # A forged state must be refused...
        bad = subprocess.Popen([sys.executable, "-u", os.path.join(SCRIPTS, "auth.py"), "--env-file", os.devnull,
                                "tiktok", "--port", str(port + 1), "--no-browser"],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        for _ in range(20):
            if bad.stdout.readline().strip().startswith("https://"):
                break
        urllib.request.urlopen("http://127.0.0.1:%d/callback?code=c&state=forged" % (port + 1)).read()
        bad.wait(timeout=10)
        self.assertNotEqual(bad.returncode, 0)
        # ...and the real one saves a token.
        urllib.request.urlopen("http://127.0.0.1:%d/callback?code=abc&state=%s" % (port, state)).read()
        out, err = proc.communicate(timeout=10)
        self.assertEqual(proc.returncode, 0, err)
        with open(store) as f:
            self.assertEqual(json.load(f)["tiktok"]["access_token"], "refreshed-token")
        self.assertNotIn("cs", out + err)

    def test_test_hook_refuses_foreign_host(self):
        r = self.run_script("tiktok.py", "check", env_extra={"HG_TEST_BASE_URL": "https://evil.example.com"})
        self.assertNotEqual(r.returncode, 0)

    def test_report_across_platforms(self):
        r = self.run_script("report.py", "--platform", "tiktok", "--platform", "x", "--platform", "youtube",
                            "--platform", "instagram")
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.loads(r.stdout)
        self.assertEqual(rep["instagram"], "not connected")
        self.assertEqual(rep["tiktok"]["total_views"], 300)
        self.assertEqual(rep["x"]["top_by_views"][0]["saves"], 3)
        self.assertEqual(rep["youtube"]["top_by_views"][0]["views"], 500)


if __name__ == "__main__":
    unittest.main()
