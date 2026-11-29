#!/usr/bin/env python3
"""henri-gram Instagram helper.

Talks to Meta's official Instagram API using only the Python standard library.

Safety model:
  * Reads credentials from the environment or a local .env file. Never prints them.
  * Only talks to graph.facebook.com or graph.instagram.com.
  * Every write (reel, publish, reply) is a dry run unless --confirm is passed.

Environment:
  IG_ACCESS_TOKEN   long-lived access token (required)
  IG_USER_ID        numeric Instagram account ID (required)
  IG_GRAPH_HOST     graph.facebook.com or graph.instagram.com (optional, auto-detected)
  IG_API_VERSION    Graph API version, default v25.0 (optional)
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_VERSION = "v25.0"
ALLOWED_HOSTS = ("graph.facebook.com", "graph.instagram.com")
LOCAL_TEST_HOSTS = ("127.0.0.1", "localhost")
TRIAL_STRATEGIES = {"manual": "MANUAL", "auto": "SS_PERFORMANCE"}
CAPTION_MAX = 2200
HASHTAG_MAX = 30


class ApiError(Exception):
    pass


def log(message):
    print(message, file=sys.stderr)


def die(message, code=1):
    log("error: " + message)
    sys.exit(code)


def out(data):
    print(json.dumps(data, indent=2, ensure_ascii=False))


def load_env(path):
    """Load KEY=VALUE lines from a .env file without overriding real env vars."""
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


class Client:
    def __init__(self):
        self.token = os.environ.get("IG_ACCESS_TOKEN", "").strip()
        self.user_id = os.environ.get("IG_USER_ID", "").strip()
        missing = [
            name
            for name, value in (("IG_ACCESS_TOKEN", self.token), ("IG_USER_ID", self.user_id))
            if not value
        ]
        if missing:
            die(
                "missing " + " and ".join(missing) + ". Set them in your shell or in a "
                ".env file in this folder. Do not paste tokens into chat."
            )
        if not self.user_id.isdigit():
            die("IG_USER_ID should be the numeric Instagram account ID.")

        version = os.environ.get("IG_API_VERSION", DEFAULT_VERSION).strip()
        host = os.environ.get("IG_GRAPH_HOST", "").strip()
        if not host:
            host = "graph.instagram.com" if self.token.startswith("IG") else "graph.facebook.com"
        if host not in ALLOWED_HOSTS:
            die("IG_GRAPH_HOST must be one of: " + ", ".join(ALLOWED_HOSTS))
        self.base = "https://%s/%s" % (host, version)

        # Test hook: lets the unit tests point at a local mock. Local hosts only,
        # so a tampered .env cannot send the token to another server.
        override = os.environ.get("IG_GRAPH_BASE_URL", "").strip()
        if override:
            parsed = urllib.parse.urlparse(override)
            if parsed.hostname not in LOCAL_TEST_HOSTS:
                die("IG_GRAPH_BASE_URL is for local tests and only accepts localhost.")
            self.base = override.rstrip("/")

    def redact(self, text):
        return text.replace(self.token, "[token]") if self.token else text

    def call(self, method, path, params=None, body=None):
        url = "%s/%s" % (self.base, path.lstrip("/"))
        if params:
            url += "?" + urllib.parse.urlencode(params)
        headers = {"Authorization": "Bearer " + self.token, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", "replace")
            try:
                err = json.loads(raw).get("error", {})
                detail = "%s (code %s, subcode %s)" % (
                    err.get("message", "unknown error"),
                    err.get("code"),
                    err.get("error_subcode"),
                )
            except (ValueError, AttributeError):
                detail = raw[:300]
            raise ApiError(self.redact("HTTP %s: %s" % (exc.code, detail)))
        except urllib.error.URLError as exc:
            raise ApiError(self.redact("network error: %s" % exc.reason))


def read_caption(args):
    if args.caption and args.caption_file:
        die("use --caption or --caption-file, not both.")
    if args.caption_file:
        with open(args.caption_file, "r", encoding="utf-8") as handle:
            return handle.read().strip()
    return (args.caption or "").strip()


def check_caption(caption):
    if len(caption) > CAPTION_MAX:
        die("caption is %d characters. Instagram allows %d." % (len(caption), CAPTION_MAX))
    tags = sum(1 for word in caption.split() if word.startswith("#"))
    if tags > HASHTAG_MAX:
        die("caption has %d hashtags. Instagram allows %d." % (tags, HASHTAG_MAX))


def require_https(url, label):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        die("%s must be a public https URL. Instagram downloads the file itself." % label)


def wait_for_container(client, container_id, timeout, interval=5):
    deadline = time.time() + timeout
    while True:
        info = client.call("GET", container_id, {"fields": "status_code,status"})
        code = info.get("status_code")
        log("container %s: %s" % (container_id, code))
        if code == "FINISHED":
            return info
        if code in ("ERROR", "EXPIRED"):
            raise ApiError("container %s ended as %s: %s" % (container_id, code, info.get("status")))
        if time.time() >= deadline:
            raise ApiError(
                "container %s is still processing after %ds. Run: ig.py status --container %s "
                "and then: ig.py publish --container %s --confirm" % (container_id, timeout, container_id, container_id)
            )
        time.sleep(interval)


def publish_container(client, container_id):
    published = client.call("POST", client.user_id + "/media_publish", body={"creation_id": container_id})
    media_id = published.get("id")
    result = {"published": True, "media_id": media_id}
    try:
        result.update(
            client.call("GET", media_id, {"fields": "id,permalink,media_product_type,is_shared_to_feed"})
        )
    except ApiError as exc:
        result["readback_error"] = str(exc)
    return result


def cmd_check(client, args):
    info = client.call("GET", client.user_id, {"fields": "username,followers_count,media_count"})
    info["api_base"] = client.base
    out(info)


def cmd_limit(client, args):
    out(client.call("GET", client.user_id + "/content_publishing_limit", {"fields": "quota_usage,config"}))


def cmd_recent(client, args):
    fields = "id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count"
    out(client.call("GET", client.user_id + "/media", {"fields": fields, "limit": args.n}))


def cmd_insights(client, args):
    try:
        out(client.call("GET", args.media + "/insights", {"metric": args.metrics}))
    except ApiError as exc:
        die("%s. Metric names change between API versions. Try a shorter --metrics list." % exc)


def cmd_reel(client, args):
    require_https(args.video_url, "--video-url")
    if args.cover_url:
        require_https(args.cover_url, "--cover-url")
    caption = read_caption(args)
    check_caption(caption)

    payload = {"media_type": "REELS", "video_url": args.video_url}
    if caption:
        payload["caption"] = caption
    if args.cover_url:
        payload["cover_url"] = args.cover_url
    if args.thumb_offset is not None:
        payload["thumb_offset"] = args.thumb_offset
    if args.trial:
        # Trial reels go to non-followers first. share_to_feed is left out on purpose.
        payload["trial_params"] = {"graduation_strategy": TRIAL_STRATEGIES[args.trial]}
    else:
        payload["share_to_feed"] = not args.no_feed

    plan = {
        "action": "publish trial reel" if args.trial else "publish reel",
        "account_id": client.user_id,
        "endpoint": "%s/%s/media" % (client.base, client.user_id),
        "payload": payload,
    }
    if not args.confirm:
        plan["dry_run"] = True
        plan["note"] = "Nothing was sent. Show this to the account owner. Re-run with --confirm after they approve."
        out(plan)
        return

    container = client.call("POST", client.user_id + "/media", body=payload)
    container_id = container.get("id")
    if not container_id:
        die("Instagram did not return a container ID.")
    log("created container %s" % container_id)
    wait_for_container(client, container_id, args.timeout)
    result = publish_container(client, container_id)
    result["trial"] = TRIAL_STRATEGIES.get(args.trial) if args.trial else None
    out(result)


def cmd_status(client, args):
    out(client.call("GET", args.container, {"fields": "status_code,status"}))


def cmd_publish(client, args):
    if not args.confirm:
        out({
            "dry_run": True,
            "action": "publish finished container",
            "container": args.container,
            "note": "Nothing was sent. Re-run with --confirm after approval.",
        })
        return
    wait_for_container(client, args.container, args.timeout)
    out(publish_container(client, args.container))


def cmd_comments(client, args):
    fields = "id,text,username,timestamp,like_count,replies{id,text,username,timestamp}"
    out(client.call("GET", args.media + "/comments", {"fields": fields, "limit": args.n}))


def cmd_reply(client, args):
    text = args.text.strip()
    if not text:
        die("--text is empty.")
    plan = {"action": "reply to comment", "comment": args.comment, "message": text}
    if not args.confirm:
        plan["dry_run"] = True
        plan["note"] = "Nothing was sent. Re-run with --confirm after approval."
        out(plan)
        return
    result = client.call("POST", args.comment + "/replies", body={"message": text})
    result["replied"] = True
    out(result)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="ig.py",
        description="henri-gram Instagram helper. Writes are dry runs unless --confirm is passed.",
    )
    parser.add_argument("--env-file", default=".env", help="path to a .env file (default: ./.env)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check", help="confirm the token works and show the account").set_defaults(func=cmd_check)
    sub.add_parser("limit", help="show posts used in the 24 hour window").set_defaults(func=cmd_limit)

    recent = sub.add_parser("recent", help="list recent posts")
    recent.add_argument("--n", type=int, default=10)
    recent.set_defaults(func=cmd_recent)

    insights = sub.add_parser("insights", help="numbers for one post")
    insights.add_argument("--media", required=True)
    insights.add_argument("--metrics", default="reach,views,likes,comments,shares,saved")
    insights.set_defaults(func=cmd_insights)

    reel = sub.add_parser("reel", help="publish a reel, or a trial reel with --trial")
    reel.add_argument("--video-url", required=True, help="public https URL of the MP4")
    reel.add_argument("--caption")
    reel.add_argument("--caption-file")
    reel.add_argument("--trial", choices=sorted(TRIAL_STRATEGIES),
                      help="publish as a trial reel. manual: owner decides in the app. auto: Instagram decides.")
    reel.add_argument("--cover-url", help="public https URL of a cover image")
    reel.add_argument("--thumb-offset", type=int, help="cover frame position in milliseconds")
    reel.add_argument("--no-feed", action="store_true", help="keep a normal reel out of the main feed")
    reel.add_argument("--timeout", type=int, default=300, help="seconds to wait for processing")
    reel.add_argument("--confirm", action="store_true", help="actually publish. Without it this is a dry run.")
    reel.set_defaults(func=cmd_reel)

    status = sub.add_parser("status", help="processing status of a container")
    status.add_argument("--container", required=True)
    status.set_defaults(func=cmd_status)

    publish = sub.add_parser("publish", help="publish a container that finished processing")
    publish.add_argument("--container", required=True)
    publish.add_argument("--timeout", type=int, default=300)
    publish.add_argument("--confirm", action="store_true")
    publish.set_defaults(func=cmd_publish)

    comments = sub.add_parser("comments", help="list comments on a post")
    comments.add_argument("--media", required=True)
    comments.add_argument("--n", type=int, default=50)
    comments.set_defaults(func=cmd_comments)

    reply = sub.add_parser("reply", help="reply to a comment")
    reply.add_argument("--comment", required=True)
    reply.add_argument("--text", required=True)
    reply.add_argument("--confirm", action="store_true")
    reply.set_defaults(func=cmd_reply)

    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    load_env(args.env_file)
    client = Client()
    try:
        args.func(client, args)
    except ApiError as exc:
        die(str(exc))


if __name__ == "__main__":
    main()
