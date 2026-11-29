#!/usr/bin/env python3
"""henri-gram Instagram helper.

Talks to Meta's official Instagram API using only the Python standard library.

Safety model:
  * Reads credentials from the environment or a local .env file. Never prints them.
  * Only talks to graph.facebook.com, graph.instagram.com and, for local file
    uploads, rupload.facebook.com.
  * Every write (reel, carousel, story, publish, reply, refresh-token) is a dry
    run unless --confirm is passed.

Environment:
  IG_ACCESS_TOKEN   long-lived access token (required)
  IG_USER_ID        numeric Instagram account ID (required)
  IG_GRAPH_HOST     graph.facebook.com or graph.instagram.com (optional, auto-detected)
  IG_API_VERSION    Graph API version, default v25.0 (optional)

Commands:
  check, limit, recent, insights, account, audience            read
  reel, carousel, story, status, publish, comments, reply      write (dry run first)
  refresh-token                                                renew an Instagram Login token
"""

import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_VERSION = "v25.0"
ALLOWED_HOSTS = ("graph.facebook.com", "graph.instagram.com")
UPLOAD_HOSTS = ("rupload.facebook.com",)
LOCAL_TEST_HOSTS = ("127.0.0.1", "localhost")
TRIAL_STRATEGIES = {"manual": "MANUAL", "auto": "SS_PERFORMANCE"}
CAPTION_MAX = 2200
HASHTAG_MAX = 30
CAROUSEL_MAX = 10
VIDEO_EXT = (".mp4", ".mov", ".m4v")

MEDIA_FIELDS = ("id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count,"
                "media_url,thumbnail_url")
MEDIA_METRICS = "reach,views,likes,comments,shares,saved,total_interactions"
MEDIA_METRICS_MIN = "reach,likes,comments,saved"
REEL_METRICS = "ig_reels_avg_watch_time,ig_reels_video_view_total_time"
ACCOUNT_TOTALS = ("reach,views,accounts_engaged,total_interactions,likes,comments,shares,saves,"
                  "profile_links_taps")
DEMOGRAPHIC_BREAKDOWNS = ("country", "city", "age", "gender")
DAY = 86400
MAX_WINDOW_DAYS = 30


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

        self.version = os.environ.get("IG_API_VERSION", DEFAULT_VERSION).strip()
        host = os.environ.get("IG_GRAPH_HOST", "").strip()
        if not host:
            host = "graph.instagram.com" if self.token.startswith("IG") else "graph.facebook.com"
        if host not in ALLOWED_HOSTS:
            die("IG_GRAPH_HOST must be one of: " + ", ".join(ALLOWED_HOSTS))
        self.host = host
        self.base = "https://%s/%s" % (host, self.version)
        self.root = "https://%s" % host
        self.testing = False

        # Test hook: lets the unit tests point at a local mock. Local hosts only,
        # so a tampered .env cannot send the token to another server.
        override = os.environ.get("IG_GRAPH_BASE_URL", "").strip()
        if override:
            parsed = urllib.parse.urlparse(override)
            if parsed.hostname not in LOCAL_TEST_HOSTS:
                die("IG_GRAPH_BASE_URL is for local tests and only accepts localhost.")
            self.base = self.root = override.rstrip("/")
            self.testing = True

    @property
    def instagram_login(self):
        return self.host == "graph.instagram.com"

    def redact(self, text):
        return text.replace(self.token, "[token]") if self.token else text

    def _open(self, request, timeout):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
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

    def call(self, method, path, params=None, body=None, timeout=60):
        url = "%s/%s" % (self.base, path.lstrip("/"))
        if params:
            url += "?" + urllib.parse.urlencode(params)
        headers = {"Authorization": "Bearer " + self.token, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        return self._open(urllib.request.Request(url, data=data, headers=headers, method=method), timeout)

    def upload(self, uri, path):
        """Resumable upload of a local file to the URI Instagram returned for a container."""
        parsed = urllib.parse.urlparse(uri)
        allowed = parsed.scheme == "https" and parsed.hostname in UPLOAD_HOSTS
        if self.testing and parsed.hostname in LOCAL_TEST_HOSTS:
            allowed = True
        if not allowed:
            raise ApiError("refusing to upload to %s: not an Instagram upload host" % parsed.hostname)
        size = os.path.getsize(path)
        with open(path, "rb") as handle:
            blob = handle.read()
        headers = {"Authorization": "OAuth " + self.token, "offset": "0", "file_size": str(size),
                   "Content-Type": "application/octet-stream"}
        return self._open(urllib.request.Request(uri, data=blob, headers=headers, method="POST"), 900)


# ---------------------------------------------------------------- shared helpers

def read_caption(args):
    if getattr(args, "caption", None) and getattr(args, "caption_file", None):
        die("use --caption or --caption-file, not both.")
    if getattr(args, "caption_file", None):
        with open(args.caption_file, "r", encoding="utf-8") as handle:
            return handle.read().strip()
    return (getattr(args, "caption", None) or "").strip()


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


def is_video(url_or_path):
    return urllib.parse.urlparse(url_or_path).path.lower().endswith(VIDEO_EXT)


def wait_for_container(client, container_id, timeout, interval=5):
    deadline = time.time() + timeout
    while True:
        info = client.call("GET", container_id, {"fields": "status_code,status"})
        code = info.get("status_code")
        log("container %s: %s" % (container_id, code))
        if code in ("FINISHED", "PUBLISHED"):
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


def metric_value(entry):
    """Insights rows come as total_value or as a values list depending on the metric."""
    if "total_value" in entry:
        return (entry.get("total_value") or {}).get("value")
    values = entry.get("values") or []
    return values[-1].get("value") if values else None


def parse_insights(data):
    return {d.get("name"): metric_value(d) for d in data or []}


# ---------------------------------------------------------------- reading: account

def windows(since, until):
    """Instagram allows at most 30 days between since and until."""
    start = since
    while start < until:
        end = min(start + MAX_WINDOW_DAYS * DAY, until)
        yield start, end
        start = end


def day_range(days, now=None):
    now = int(now or time.time())
    until = now - now % DAY  # midnight UTC today: complete days only
    return until - days * DAY, until


def account_totals(client, since, until, warnings):
    totals = {}
    for start, end in windows(since, until):
        params = {"period": "day", "metric_type": "total_value", "since": start, "until": end}
        try:
            rows = client.call("GET", client.user_id + "/insights", dict(params, metric=ACCOUNT_TOTALS)).get("data")
            found = parse_insights(rows)
        except ApiError:
            # One renamed metric fails the whole call, so fall back to one metric at a time.
            found = {}
            for metric in ACCOUNT_TOTALS.split(","):
                try:
                    rows = client.call("GET", client.user_id + "/insights", dict(params, metric=metric)).get("data")
                    found.update(parse_insights(rows))
                except ApiError as exc:
                    warn(warnings, "account metric %s unavailable: %s" % (metric, exc))
        for key, value in found.items():
            if isinstance(value, (int, float)):
                totals[key] = totals.get(key, 0) + value
        try:
            rows = client.call("GET", client.user_id + "/insights",
                               dict(params, metric="follows_and_unfollows", breakdown="follow_type")).get("data")
            for row in rows or []:
                for b in ((row.get("total_value") or {}).get("breakdowns") or []):
                    for r in b.get("results") or []:
                        kind = (r.get("dimension_values") or [""])[0].upper()
                        key = "follows" if kind == "FOLLOWER" else "unfollows" if kind == "NON_FOLLOWER" else None
                        if key:
                            totals[key] = totals.get(key, 0) + (r.get("value") or 0)
        except ApiError as exc:
            warn(warnings, "follows and unfollows unavailable: %s" % exc)
    return totals


def account_daily(client, metric, since, until, warnings):
    series = []
    for start, end in windows(since, until):
        try:
            rows = client.call("GET", client.user_id + "/insights",
                               {"metric": metric, "period": "day", "since": start, "until": end}).get("data") or []
        except ApiError as exc:
            warn(warnings, "daily %s unavailable: %s" % (metric, exc))
            return series
        for row in rows:
            for v in row.get("values") or []:
                if v.get("end_time"):
                    # end_time marks the end of the day it counts, so step back a day.
                    end = datetime.datetime.strptime(v["end_time"][:10], "%Y-%m-%d") - datetime.timedelta(days=1)
                    series.append({"date": end.strftime("%Y-%m-%d"), "value": v.get("value") or 0})
    seen, unique = set(), []
    for point in sorted(series, key=lambda p: p["date"]):
        if point["date"] not in seen:
            seen.add(point["date"])
            unique.append(point)
    return unique


def audience(client, warnings):
    result = {}
    for breakdown in DEMOGRAPHIC_BREAKDOWNS:
        params = {"metric": "follower_demographics", "period": "lifetime", "metric_type": "total_value",
                  "breakdown": breakdown}
        rows = None
        for extra in ({"timeframe": "this_month"}, {}):
            try:
                rows = client.call("GET", client.user_id + "/insights", dict(params, **extra)).get("data")
                break
            except ApiError as exc:
                last = exc
        if rows is None:
            warn(warnings, "follower %s unavailable (Instagram needs 100+ followers): %s" % (breakdown, last))
            continue
        items = []
        for row in rows or []:
            for b in ((row.get("total_value") or {}).get("breakdowns") or []):
                for r in b.get("results") or []:
                    items.append({"key": ", ".join(r.get("dimension_values") or []), "value": r.get("value") or 0})
        result[breakdown] = sorted(items, key=lambda i: i["value"], reverse=True)
    return result


def online_followers(client, warnings):
    since, until = day_range(2)
    try:
        rows = client.call("GET", client.user_id + "/insights",
                           {"metric": "online_followers", "period": "lifetime", "since": since, "until": until}).get("data")
    except ApiError as exc:
        warn(warnings, "online followers unavailable: %s" % exc)
        return {}
    value = parse_insights(rows).get("online_followers")
    return {str(k): v for k, v in value.items()} if isinstance(value, dict) else {}


def warn(warnings, message):
    if warnings is not None and message not in warnings:
        warnings.append(message)


# ---------------------------------------------------------------- reading: media

def list_media(client, n):
    items, after = [], None
    while len(items) < n:
        params = {"fields": MEDIA_FIELDS, "limit": min(50, n - len(items))}
        if after:
            params["after"] = after
        page = client.call("GET", client.user_id + "/media", params)
        items.extend(page.get("data") or [])
        after = ((page.get("paging") or {}).get("cursors") or {}).get("after")
        if not after or not (page.get("paging") or {}).get("next"):
            break
    return items[:n]


def media_insights(client, media_id, warnings):
    for metrics in (MEDIA_METRICS, MEDIA_METRICS_MIN):
        try:
            return parse_insights(client.call("GET", media_id + "/insights", {"metric": metrics}).get("data"))
        except ApiError as exc:
            last = exc
    warn(warnings, "insights unavailable for some posts (older posts or posts made before the account "
                   "turned professional): %s" % last)
    return {}


def media_with_insights(client, n, warnings, reel_detail=25):
    rows = []
    for m in list_media(client, n):
        stats = media_insights(client, m["id"], warnings)
        row = {
            "id": m.get("id"), "caption": m.get("caption") or "", "permalink": m.get("permalink"),
            "timestamp": m.get("timestamp"), "media_type": m.get("media_type"),
            "product": m.get("media_product_type"),
            "format": fmt(m), "thumb": m.get("thumbnail_url") or m.get("media_url"),
            "likes": stats.get("likes", m.get("like_count")), "comments": stats.get("comments", m.get("comments_count")),
            "reach": stats.get("reach"), "views": stats.get("views"), "shares": stats.get("shares"),
            "saved": stats.get("saved"), "total_interactions": stats.get("total_interactions"),
        }
        rows.append(row)
    for row in [r for r in rows if r["format"] == "Reel"][:reel_detail]:
        try:
            extra = parse_insights(client.call("GET", row["id"] + "/insights", {"metric": REEL_METRICS}).get("data"))
            row["avg_watch_ms"] = extra.get("ig_reels_avg_watch_time")
            row["total_watch_ms"] = extra.get("ig_reels_video_view_total_time")
        except ApiError as exc:
            warn(warnings, "reel watch time unavailable: %s" % exc)
            break
    return rows


def fmt(m):
    if m.get("media_product_type") == "REELS":
        return "Reel"
    if m.get("media_type") == "CAROUSEL_ALBUM":
        return "Carousel"
    if m.get("media_type") == "VIDEO":
        return "Video"
    return "Photo"


def dashboard_data(client, days=30, n=50):
    """Everything the dashboard shows, in one structure. Read only."""
    warnings = []
    since, until = day_range(days)
    profile = client.call("GET", client.user_id, {
        "fields": "username,name,profile_picture_url,followers_count,follows_count,media_count"})
    data = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "range": {"days": days, "since": since, "until": until},
        "account": profile,
        "totals": account_totals(client, since, until, warnings),
        "daily": {
            "reach": account_daily(client, "reach", since, until, warnings),
            "follower_count": account_daily(client, "follower_count", max(since, until - MAX_WINDOW_DAYS * DAY),
                                            until, warnings),
        },
        "media": media_with_insights(client, n, warnings),
        "audience": audience(client, warnings),
        "online": online_followers(client, warnings),
        "warnings": warnings,
    }
    if days > MAX_WINDOW_DAYS:
        warn(warnings, "Instagram only keeps daily new-follower counts for the last 30 days.")
    return data


# ---------------------------------------------------------------- commands: read

def cmd_check(client, args):
    info = client.call("GET", client.user_id, {"fields": "username,followers_count,media_count"})
    info["api_base"] = client.base
    info["login"] = "instagram" if client.instagram_login else "facebook"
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


def cmd_account(client, args):
    warnings = []
    since, until = day_range(args.days)
    out({
        "days": args.days,
        "totals": account_totals(client, since, until, warnings),
        "daily_reach": account_daily(client, "reach", since, until, warnings),
        "daily_new_followers": account_daily(client, "follower_count",
                                             max(since, until - MAX_WINDOW_DAYS * DAY), until, warnings),
        "warnings": warnings,
    })


def cmd_audience(client, args):
    warnings = []
    out({"followers": audience(client, warnings), "online_by_hour": online_followers(client, warnings),
         "warnings": warnings})


def cmd_status(client, args):
    out(client.call("GET", args.container, {"fields": "status_code,status"}))


def cmd_comments(client, args):
    fields = "id,text,username,timestamp,like_count,replies{id,text,username,timestamp}"
    out(client.call("GET", args.media + "/comments", {"fields": fields, "limit": args.n}))


# ---------------------------------------------------------------- commands: write

def dry(plan, note="Nothing was sent. Show this to the account owner. Re-run with --confirm after they approve."):
    plan["dry_run"] = True
    plan["note"] = note
    out(plan)


def cmd_reel(client, args):
    if bool(args.video_url) == bool(args.video):
        die("give exactly one of --video-url (public https) or --video (local file).")
    if args.video_url:
        require_https(args.video_url, "--video-url")
    else:
        if not os.path.isfile(args.video):
            die("file not found: %s" % args.video)
        if client.instagram_login:
            die("uploading a local file needs a Facebook Login token (graph.facebook.com). With Instagram "
                "Login, upload the file to a host and pass --video-url. See references/setup.md.")
    if args.cover_url:
        require_https(args.cover_url, "--cover-url")
    caption = read_caption(args)
    check_caption(caption)

    payload = {"media_type": "REELS"}
    if args.video_url:
        payload["video_url"] = args.video_url
    else:
        payload["upload_type"] = "resumable"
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
    if args.video:
        plan["local_file"] = {"path": args.video, "megabytes": round(os.path.getsize(args.video) / 1048576.0, 1)}
    if not args.confirm:
        dry(plan)
        return

    container = client.call("POST", client.user_id + "/media", body=payload)
    container_id = container.get("id")
    if not container_id:
        die("Instagram did not return a container ID.")
    log("created container %s" % container_id)
    if args.video:
        if not container.get("uri"):
            die("Instagram did not return an upload URI for the local file.")
        client.upload(container["uri"], args.video)
        log("uploaded %s" % os.path.basename(args.video))
    wait_for_container(client, container_id, args.timeout)
    result = publish_container(client, container_id)
    result["trial"] = TRIAL_STRATEGIES.get(args.trial) if args.trial else None
    out(result)


def cmd_carousel(client, args):
    items = args.item_url or []
    if not 2 <= len(items) <= CAROUSEL_MAX:
        die("a carousel takes 2 to %d --item-url values (public https images or videos)." % CAROUSEL_MAX)
    for url in items:
        require_https(url, "--item-url")
    caption = read_caption(args)
    check_caption(caption)
    children = [
        {"media_type": "VIDEO", "video_url": u, "is_carousel_item": True} if is_video(u)
        else {"image_url": u, "is_carousel_item": True}
        for u in items
    ]
    plan = {"action": "publish carousel", "account_id": client.user_id, "slides": len(children),
            "children": children, "caption": caption}
    if not args.confirm:
        dry(plan)
        return
    ids = []
    for index, child in enumerate(children, 1):
        made = client.call("POST", client.user_id + "/media", body=child)
        if not made.get("id"):
            die("Instagram did not return a container for slide %d." % index)
        ids.append(made["id"])
        log("slide %d/%d: container %s" % (index, len(children), made["id"]))
    for cid, child in zip(ids, children):
        if child.get("media_type") == "VIDEO":
            wait_for_container(client, cid, args.timeout)
    parent = {"media_type": "CAROUSEL", "children": ",".join(ids)}
    if caption:
        parent["caption"] = caption
    made = client.call("POST", client.user_id + "/media", body=parent)
    if not made.get("id"):
        die("Instagram did not return the carousel container.")
    wait_for_container(client, made["id"], args.timeout)
    out(publish_container(client, made["id"]))


def cmd_story(client, args):
    if bool(args.image_url) == bool(args.video_url):
        die("give exactly one of --image-url or --video-url.")
    url = args.image_url or args.video_url
    require_https(url, "--image-url" if args.image_url else "--video-url")
    payload = {"media_type": "STORIES", ("image_url" if args.image_url else "video_url"): url}
    plan = {"action": "publish story", "account_id": client.user_id, "payload": payload,
            "note_after": "Stories disappear after 24 hours. Links and stickers are added in the app."}
    if not args.confirm:
        dry(plan)
        return
    made = client.call("POST", client.user_id + "/media", body=payload)
    if not made.get("id"):
        die("Instagram did not return a container ID.")
    wait_for_container(client, made["id"], args.timeout)
    out(publish_container(client, made["id"]))


def cmd_publish(client, args):
    if not args.confirm:
        dry({"action": "publish finished container", "container": args.container},
            "Nothing was sent. Re-run with --confirm after approval.")
        return
    wait_for_container(client, args.container, args.timeout)
    out(publish_container(client, args.container))


def cmd_reply(client, args):
    text = args.text.strip()
    if not text:
        die("--text is empty.")
    plan = {"action": "reply to comment", "comment": args.comment, "message": text}
    if not args.confirm:
        dry(plan, "Nothing was sent. Re-run with --confirm after approval.")
        return
    result = client.call("POST", args.comment + "/replies", body={"message": text})
    result["replied"] = True
    out(result)


def replace_env_value(path, key, value):
    lines, found = [], False
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as handle:
            for line in handle:
                if re.match(r"^\s*%s\s*=" % re.escape(key), line):
                    lines.append("%s=%s\n" % (key, value))
                    found = True
                else:
                    lines.append(line)
    if not found:
        lines.append("%s=%s\n" % (key, value))
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.writelines(lines)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def cmd_refresh_token(client, args):
    if not client.instagram_login:
        die("refresh-token works for Instagram Login tokens (they start with IG). For a Facebook Login token, "
            "generate a new long-lived token in the Meta developer app.")
    if not os.path.isfile(args.env_file):
        die("refresh-token rewrites IG_ACCESS_TOKEN in %s, and that file does not exist. If the token lives in "
            "your shell, refresh it in the Meta developer app instead." % args.env_file)
    plan = {"action": "renew the long-lived Instagram token", "writes": os.path.abspath(args.env_file),
            "rule": "the token must be at least 24 hours old and not expired"}
    if not args.confirm:
        dry(plan, "Nothing was sent. Re-run with --confirm to renew. The new token is written to the .env file, "
                  "never printed.")
        return
    url = client.root + "/refresh_access_token?" + urllib.parse.urlencode(
        {"grant_type": "ig_refresh_token", "access_token": client.token})
    result = client._open(urllib.request.Request(url, headers={"Accept": "application/json"}), 60)
    new = result.get("access_token")
    if not new:
        die("Instagram did not return a new token.")
    expires = int(time.time()) + int(result.get("expires_in") or 0)
    replace_env_value(args.env_file, "IG_ACCESS_TOKEN", new)
    replace_env_value(args.env_file, "IG_TOKEN_EXPIRES_AT",
                      datetime.datetime.fromtimestamp(expires, datetime.timezone.utc).strftime("%Y-%m-%d"))
    out({"renewed": True, "expires_in_days": int(result.get("expires_in") or 0) // DAY,
         "written_to": os.path.abspath(args.env_file)})


# ---------------------------------------------------------------- CLI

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

    account = sub.add_parser("account", help="account totals and daily reach and follows")
    account.add_argument("--days", type=int, default=30, choices=[7, 14, 30, 60, 90])
    account.set_defaults(func=cmd_account)

    sub.add_parser("audience", help="follower countries, cities, ages, genders and online hours").set_defaults(
        func=cmd_audience)

    reel = sub.add_parser("reel", help="publish a reel, or a trial reel with --trial")
    reel.add_argument("--video-url", help="public https URL of the MP4")
    reel.add_argument("--video", help="local MP4 (Facebook Login tokens only)")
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

    carousel = sub.add_parser("carousel", help="publish a carousel of 2 to 10 images or videos")
    carousel.add_argument("--item-url", action="append", help="public https URL, repeat per slide, in order")
    carousel.add_argument("--caption")
    carousel.add_argument("--caption-file")
    carousel.add_argument("--timeout", type=int, default=300)
    carousel.add_argument("--confirm", action="store_true")
    carousel.set_defaults(func=cmd_carousel)

    story = sub.add_parser("story", help="publish a story from an image or video URL")
    story.add_argument("--image-url")
    story.add_argument("--video-url")
    story.add_argument("--timeout", type=int, default=300)
    story.add_argument("--confirm", action="store_true")
    story.set_defaults(func=cmd_story)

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

    refresh = sub.add_parser("refresh-token", help="renew a long-lived Instagram Login token in .env")
    refresh.add_argument("--confirm", action="store_true")
    refresh.set_defaults(func=cmd_refresh_token)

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
