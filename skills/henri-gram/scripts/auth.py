#!/usr/bin/env python3
"""Connect TikTok, X or YouTube to henri-gram with OAuth, in your own terminal.

  python auth.py tiktok        # opens the browser, you approve, token is saved locally
  python auth.py x
  python auth.py youtube
  python auth.py status        # which platforms are connected (never shows tokens)
  python auth.py refresh x     # force a token refresh
  python auth.py forget x      # delete one platform's stored token

Run this yourself, not through the agent: it opens a browser and listens on
127.0.0.1 for the redirect. Tokens are written to .henri-gram/tokens.json
(mode 600). Keep that folder out of git.

Instagram uses a long-lived token in .env instead. See references/setup.md.
"""

import argparse
import base64
import hashlib
import http.server
import os
import secrets
import sys
import threading
import time
import urllib.parse
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as c  # noqa: E402

DEFAULT_PORT = 8765


def pkce_pair(style):
    verifier = secrets.token_urlsafe(64)[:96]
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    if style == "hex":
        # TikTok desktop login wants the hex encoding of the SHA-256 digest.
        challenge = digest.hex()
    else:
        challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def authorize_url(platform, redirect_uri, state, challenge):
    p = c.PROVIDERS[platform]
    client_id = os.environ.get(p["client_id_env"], "").strip()
    params = {
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "scope": p["scopes"],
    }
    if platform == "tiktok":
        params["client_key"] = client_id
    else:
        params["client_id"] = client_id
    if platform == "youtube":
        params.update({"access_type": "offline", "prompt": "consent", "include_granted_scopes": "true"})
    return p["authorize"] + "?" + urllib.parse.urlencode(params)


class Catcher(http.server.BaseHTTPRequestHandler):
    result = {}

    def log_message(self, *args):
        pass

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/callback":
            self.send_response(404)
            self.end_headers()
            return
        query = dict(urllib.parse.parse_qsl(parsed.query))
        Catcher.result = query
        ok = "code" in query
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        message = "henri-gram is connected. You can close this tab." if ok else "Authorization failed: %s" % (
            query.get("error_description") or query.get("error") or "no code returned")
        self.wfile.write(("<html><body style='font-family:sans-serif;padding:40px'><h2>%s</h2></body></html>"
                          % message).encode("utf-8"))


def exchange(platform, code, verifier, redirect_uri):
    p = c.PROVIDERS[platform]
    client_id = os.environ.get(p["client_id_env"], "").strip()
    secret = os.environ.get(p["client_secret_env"], "").strip()
    fields = {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri,
              "code_verifier": verifier}
    basic = None
    if platform == "tiktok":
        fields.update({"client_key": client_id, "client_secret": secret})
    elif platform == "x":
        fields["client_id"] = client_id
        basic = (client_id, secret) if secret else None
    else:
        fields.update({"client_id": client_id, "client_secret": secret})
    response = c.post_form(c.token_url(platform), fields, basic)
    if "access_token" not in response:
        # TikTok wraps errors in a 200 response.
        c.die("%s did not return a token: %s" % (
            platform, response.get("error_description") or response.get("error") or "unknown error"))
    return response


def connect(platform, port, open_browser=True, wait=300):
    p = c.PROVIDERS[platform]
    missing = [name for name in (p["client_id_env"],) if not os.environ.get(name, "").strip()]
    if platform in ("tiktok", "youtube") and not os.environ.get(p["client_secret_env"], "").strip():
        missing.append(p["client_secret_env"])
    if missing:
        c.die("set %s in .env first. See references/setup.md." % " and ".join(missing))

    redirect_uri = "http://127.0.0.1:%d/callback" % port
    state = secrets.token_urlsafe(24)
    verifier, challenge = pkce_pair(p["pkce"])
    url = authorize_url(platform, redirect_uri, state, challenge)

    Catcher.result = {}
    server = http.server.HTTPServer(("127.0.0.1", port), Catcher)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print("Redirect URI (register this exact value in the %s developer app):\n  %s\n" % (platform, redirect_uri))
    print("Open this link and approve access:\n  %s\n" % url)
    if open_browser:
        webbrowser.open(url)
    deadline = time.time() + wait
    while not Catcher.result and time.time() < deadline:
        time.sleep(0.2)
    server.shutdown()
    result = Catcher.result
    if not result:
        c.die("timed out waiting for the browser redirect.")
    if result.get("state") != state:
        c.die("state did not match. Start again; do not reuse an old link.")
    if "code" not in result:
        c.die("authorization was refused: %s" % (result.get("error_description") or result.get("error")))
    entry = c.save_token(platform, exchange(platform, result["code"], verifier, redirect_uri))
    print("%s connected. Scopes: %s" % (platform, entry.get("scope") or "(not reported)"))
    print("Token saved to %s. Never commit that file." % c.token_file())


def status():
    store = c.read_store()
    now = time.time()
    report = {}
    for platform in ("tiktok", "x", "youtube"):
        entry = store.get(platform)
        env_token = bool(os.environ.get(c.ENV_TOKEN[platform], "").strip())
        if not entry:
            report[platform] = "env token set" if env_token else "not connected"
            continue
        left = int(entry.get("expires_at", 0) - now)
        report[platform] = {
            "connected": True,
            "access_token_expires_in_min": max(left // 60, 0),
            "has_refresh_token": bool(entry.get("refresh_token")),
            "scope": entry.get("scope"),
        }
    report["instagram"] = "env token set" if os.environ.get("IG_ACCESS_TOKEN", "").strip() else "not configured"
    c.out(report)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Connect a platform to henri-gram with OAuth.")
    c.add_env_arg(parser)
    parser.add_argument("action", help="tiktok | x | youtube | status | refresh | forget")
    parser.add_argument("platform", nargs="?", help="for refresh and forget")
    parser.add_argument("--port", type=int, default=int(os.environ.get("HG_AUTH_PORT", DEFAULT_PORT)))
    parser.add_argument("--no-browser", action="store_true", help="print the link instead of opening it")
    args = parser.parse_args(argv)
    c.load_env(args.env_file)

    if args.action in c.PROVIDERS:
        connect(args.action, args.port, open_browser=not args.no_browser)
    elif args.action == "status":
        status()
    elif args.action == "refresh":
        if args.platform not in c.PROVIDERS:
            c.die("refresh needs a platform: tiktok, x or youtube.")
        c.refresh(args.platform)
        print("%s token refreshed." % args.platform)
    elif args.action == "forget":
        store = c.read_store()
        if store.pop(args.platform, None) is None:
            c.die("%s has no stored token." % args.platform)
        c.write_store(store)
        print("%s token deleted. Revoke the app in that platform's settings too." % args.platform)
    else:
        c.die("unknown action %r." % args.action)


if __name__ == "__main__":
    main()
