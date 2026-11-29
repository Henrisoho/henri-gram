#!/usr/bin/env python3
"""Instagram stats dashboard, served on your own machine.

  python dashboard.py                    # opens http://127.0.0.1:8787 with your live numbers
  python dashboard.py --demo             # sample data, no account needed
  python dashboard.py --export stats.html --days 30
                                         # one self-contained HTML file to share, no token inside

The token stays in this process. The browser only ever sees numbers.
The server listens on 127.0.0.1 only and rejects requests for any other host name.
Numbers are cached for 15 minutes so the page stays well inside Instagram's rate limits.
"""

import argparse
import datetime
import http.server
import json
import os
import random
import sys
import threading
import time
import urllib.parse
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ig  # noqa: E402

TEMPLATE = os.path.join(HERE, "dashboard.html")
CACHE_SECONDS = 15 * 60
RANGES = (7, 30, 90)


# ---------------------------------------------------------------- data

def cache_path(days):
    folder = os.path.dirname(os.environ.get("HG_TOKEN_FILE", "").strip() or os.path.join(".henri-gram", "x"))
    return os.path.join(folder or ".", "ig-dashboard-%d.json" % days)


def live_data(days, refresh=False, n=50):
    path = cache_path(days)
    if not refresh and os.path.isfile(path) and time.time() - os.path.getmtime(path) < CACHE_SECONDS:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        data["cached"] = True
        return data
    client = ig.Client()
    data = ig.dashboard_data(client, days=days, n=n)
    since = data["range"]["since"]
    data["previous"] = ig.account_totals(client, since - days * ig.DAY, since, None)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    os.chmod(path, 0o600)
    data["cached"] = False
    return data


def demo_data(days):
    """Plausible sample numbers so the dashboard can be tried without an account."""
    rng = random.Random(7)
    now = int(time.time())
    until = now - now % ig.DAY
    since = until - days * ig.DAY
    formats = [("Reel", "VIDEO", "REELS"), ("Carousel", "CAROUSEL_ALBUM", "FEED"), ("Photo", "IMAGE", "FEED")]
    captions = [
        "3 mistakes founders make with their first hire #startups #hiring",
        "How we cut our burn by 40% without layoffs #founders #finance",
        "The cold email that got us 12 meetings #sales #outreach",
        "Behind the scenes of our launch week #buildinpublic",
        "Private credit, explained in 60 seconds #privatecredit #finance",
        "What I wish I knew at 22 #founders #advice",
        "Our hiring scorecard, free to copy #hiring #startups",
        "Miami tech is not what you think #miami #startups",
        "The one metric investors asked about #fundraising #founders",
        "A day in the life of a one-man desk #buildinpublic #finance",
    ]
    media = []
    for i in range(48):
        name, mtype, product = formats[0] if i % 3 != 2 else formats[1 + (i % 2)]
        posted = until - int((i + 0.3) * (90.0 / 48) * ig.DAY) + rng.randint(9, 21) * 3600
        when = datetime.datetime.fromtimestamp(posted, datetime.timezone.utc)
        base = {"Reel": 4200, "Carousel": 2600, "Photo": 1300}[name]
        boost = 1.6 if when.weekday() in (1, 3) else 1.0
        boost *= 1.4 if 17 <= when.hour <= 20 else 1.0
        reach = int(base * boost * rng.uniform(0.35, 2.4))
        likes = int(reach * rng.uniform(0.03, 0.08))
        comments = int(likes * rng.uniform(0.04, 0.15))
        shares = int(reach * rng.uniform(0.002, 0.02))
        saved = int(reach * rng.uniform(0.004, 0.03) * (1.8 if name == "Carousel" else 1))
        media.append({
            "id": str(17900000000000000 + i), "caption": captions[i % len(captions)],
            "permalink": "https://www.instagram.com/", "timestamp": when.strftime("%Y-%m-%dT%H:%M:%S+0000"),
            "media_type": mtype, "product": product, "format": name, "thumb": None,
            "likes": likes, "comments": comments, "reach": reach,
            "views": int(reach * (rng.uniform(1.5, 2.6) if name == "Reel" else rng.uniform(1.1, 1.4))),
            "shares": shares, "saved": saved, "total_interactions": likes + comments + shares + saved,
            "avg_watch_ms": rng.randint(4200, 14500) if name == "Reel" else None,
        })
    reach_days, follows_days = [], []
    for d in range(days):
        date = datetime.datetime.fromtimestamp(since + d * ig.DAY, datetime.timezone.utc).strftime("%Y-%m-%d")
        weekly = 1.25 if (d % 7) in (1, 3) else 0.95
        reach_days.append({"date": date, "value": int(rng.uniform(900, 1600) * weekly * (1 + d / (days * 3.0)))})
        if d >= days - 30:
            follows_days.append({"date": date, "value": max(0, int(rng.gauss(14, 6)))})
    total_reach = sum(p["value"] for p in reach_days)

    def totals(scale):
        return {"reach": int(total_reach * scale), "views": int(total_reach * 2.3 * scale),
                "accounts_engaged": int(total_reach * 0.061 * scale),
                "total_interactions": int(total_reach * 0.083 * scale), "likes": int(total_reach * 0.06 * scale),
                "comments": int(total_reach * 0.004 * scale), "shares": int(total_reach * 0.009 * scale),
                "saves": int(total_reach * 0.01 * scale), "profile_links_taps": int(total_reach * 0.0031 * scale),
                "follows": int(days * 14 * scale), "unfollows": int(days * 3.1 * scale)}

    def items(pairs):
        return [{"key": k, "value": v} for k, v in pairs]

    return {
        "demo": True,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "range": {"days": days, "since": since, "until": until},
        "account": {"username": "demo.brand", "name": "Demo Brand", "profile_picture_url": None,
                    "followers_count": 12840, "follows_count": 412, "media_count": 318},
        "totals": totals(1.0),
        "previous": totals(0.82),
        "daily": {"reach": reach_days, "follower_count": follows_days},
        "media": media,
        "audience": {
            "country": items([("US", 6120), ("BR", 1410), ("GB", 980), ("CA", 760), ("MX", 640), ("ES", 410),
                              ("DE", 330), ("FR", 290), ("CO", 240), ("AR", 210)]),
            "city": items([("Miami, Florida", 2210), ("New York, New York", 1330), ("Sao Paulo, Sao Paulo", 610),
                           ("London, England", 520), ("Los Angeles, California", 470), ("Toronto, Ontario", 390)]),
            "age": items([("18-24", 2150), ("25-34", 5480), ("35-44", 3120), ("45-54", 1260), ("55-64", 520),
                          ("65+", 160), ("13-17", 150)]),
            "gender": items([("M", 7310), ("F", 5120), ("U", 410)]),
        },
        "online": {str(h): int(400 + 900 * max(0, 1 - abs(h - 19) / 9.0) + rng.randint(0, 120)) for h in range(24)},
        "warnings": ["Sample data. Run without --demo to see your own account."],
        "cached": False,
    }


# ---------------------------------------------------------------- page

def page(mode, data=None):
    with open(TEMPLATE, "r", encoding="utf-8") as handle:
        html = handle.read()
    boot = {"mode": mode, "ranges": list(RANGES)}
    if data is not None:
        boot["data"] = data
    # Keep the JSON from closing the script tag early.
    payload = json.dumps(boot).replace("</", "<\\/").replace("<!--", "<\\!--")
    return html.replace("/*__BOOT__*/null", payload)


class Handler(http.server.BaseHTTPRequestHandler):
    demo = False
    port = 0

    def log_message(self, fmt, *args):
        pass

    def _host_ok(self):
        host = (self.headers.get("Host") or "").lower()
        return host in ("127.0.0.1:%d" % self.port, "localhost:%d" % self.port)

    def _send(self, status, body, ctype, extra=None):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' https: data:; style-src 'unsafe-inline'; "
                         "script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, "forbidden", "text/plain")
        parsed = urllib.parse.urlparse(self.path)
        query = dict(urllib.parse.parse_qsl(parsed.query))
        try:
            days = int(query.get("days", 30))
        except ValueError:
            days = 30
        if days not in RANGES:
            days = 30
        if parsed.path == "/":
            return self._send(200, page("demo" if self.demo else "live"), "text/html; charset=utf-8")
        if parsed.path in ("/api/data", "/export"):
            try:
                data = demo_data(days) if self.demo else live_data(days, refresh=query.get("refresh") == "1")
            except SystemExit:
                return self._send(500, json.dumps({"error": "Instagram is not configured. Check IG_ACCESS_TOKEN "
                                                            "and IG_USER_ID in .env, then run ig.py check."}),
                                  "application/json")
            except ig.ApiError as exc:
                return self._send(502, json.dumps({"error": str(exc)}), "application/json")
            if parsed.path == "/api/data":
                return self._send(200, json.dumps(data), "application/json")
            name = "instagram-%s-%dd.html" % (data["generated_at"][:10], days)
            return self._send(200, page("snapshot", data), "text/html; charset=utf-8",
                              {"Content-Disposition": 'attachment; filename="%s"' % name})
        return self._send(404, "not found", "text/plain")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Instagram stats dashboard on 127.0.0.1.")
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--demo", action="store_true", help="sample data, no account needed")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--export", metavar="FILE", help="write a self-contained HTML snapshot and exit")
    parser.add_argument("--days", type=int, default=30, choices=RANGES, help="range for --export")
    args = parser.parse_args(argv)
    ig.load_env(args.env_file)

    if args.export:
        data = demo_data(args.days) if args.demo else live_data(args.days)
        with open(args.export, "w", encoding="utf-8") as handle:
            handle.write(page("snapshot", data))
        print(json.dumps({"exported": os.path.abspath(args.export), "days": args.days,
                          "note": "Contains numbers and post links only, no token. Post thumbnails expire "
                                  "after a while because Instagram rotates image links."}, indent=2))
        return

    if not args.demo:
        ig.Client()  # fail fast, with a clear message, if credentials are missing
    Handler.demo = args.demo
    Handler.port = args.port
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = "http://127.0.0.1:%d/" % args.port
    print("henri-gram dashboard: %s%s" % (url, "  (sample data)" if args.demo else ""))
    print("Press Ctrl+C to stop.")
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    main()
