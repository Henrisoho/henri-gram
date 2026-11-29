#!/usr/bin/env python3
"""henri-gram X (Twitter) helper, official X API v2.

X API access is pay-per-use: there is no free tier for new developer accounts.
Every write prints an estimated cost before it runs. Check current rates at
developer.x.com and set X_COST_PER_POST / X_COST_PER_POST_WITH_URL in .env.

  python x.py check
  python x.py post --text "..."                         # dry run
  python x.py post --text-file post.txt --media clip.mp4 --confirm
  python x.py post --text "..." --reply-to <post id> --confirm
  python x.py thread --file thread.md                   # posts split by a line of ---
  python x.py recent --n 20
  python x.py metrics --ids id1,id2
  python x.py mentions --n 20

In a thread file, a line like ![](images/chart.png) attaches that file to its post.
Connect first with: python auth.py x
"""

import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as c  # noqa: E402

BASE = "https://api.x.com/2"
ALLOWED = ("api.x.com", "api.twitter.com")
URL_RE = re.compile(r"https?://\S+")
MEDIA_RE = re.compile(r"^!\[[^\]]*\]\(([^)]+)\)\s*$", re.M)
CHUNK = 4 * 1024 * 1024
POST_LIMIT = 280
TWEET_FIELDS = "created_at,public_metrics,conversation_id"


def client():
    return c.Client("x", BASE, ALLOWED)


def cost(texts):
    per = float(os.environ.get("X_COST_PER_POST", "0.015"))
    per_url = float(os.environ.get("X_COST_PER_POST_WITH_URL", "0.20"))
    total = sum(per_url if URL_RE.search(t) else per for t in texts)
    return round(total, 4)


def ledger_path():
    return os.path.join(os.path.dirname(c.token_file()) or ".", "x-spend.json")


def month_key():
    return time.strftime("%Y-%m")


def spent_this_month():
    path = ledger_path()
    if not os.path.isfile(path):
        return 0.0
    with open(path, "r", encoding="utf-8") as handle:
        try:
            return float(json.load(handle).get(month_key(), {}).get("usd", 0))
        except ValueError:
            return 0.0


def budget_status(estimate):
    """Monthly spend cap from X_MONTHLY_BUDGET_USD. Estimates only; X's console is the real bill."""
    spent = spent_this_month()
    raw = os.environ.get("X_MONTHLY_BUDGET_USD", "").strip()
    status = {"spent_this_month_usd": round(spent, 4), "this_action_usd": estimate}
    if not raw:
        status["budget"] = "none set. Add X_MONTHLY_BUDGET_USD to .env to cap spend."
        return status, True
    budget = float(raw)
    status["budget_usd"] = budget
    status["left_after_usd"] = round(budget - spent - estimate, 4)
    return status, spent + estimate <= budget


def record_spend(amount, ids):
    path = ledger_path()
    data = {}
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as handle:
            try:
                data = json.load(handle)
            except ValueError:
                data = {}
    month = data.setdefault(month_key(), {"usd": 0.0, "posts": []})
    month["usd"] = round(float(month["usd"]) + amount, 4)
    month["posts"].extend(ids)
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)


def enforce_budget(plan, estimate):
    status, ok = budget_status(estimate)
    plan["budget"] = status
    if not ok:
        c.out(plan)
        c.die("this would pass the monthly X budget. Raise X_MONTHLY_BUDGET_USD or wait for next month.")


def weighted_length(text):
    """X counts every link as 23 characters."""
    return len(URL_RE.sub("x" * 23, text))


def check_text(text, allow_long):
    if not text:
        c.die("post text is empty.")
    n = weighted_length(text)
    if n > POST_LIMIT and not allow_long:
        c.die("post is %d characters (links count as 23). X allows %d without Premium. "
              "Shorten it, split it into a thread, or pass --long if the account has Premium." % (n, POST_LIMIT))


def media_category(path):
    ctype = c.guess_type(path)
    if ctype.startswith("video/"):
        return ctype, "tweet_video"
    if ctype == "image/gif":
        return ctype, "tweet_gif"
    if ctype.startswith("image/"):
        return ctype, "tweet_image"
    c.die("unsupported media type for %s. Use MP4, MOV, PNG, JPG, GIF or WEBP." % path)


def upload_media(cl, path, timeout):
    size = c.require_file(path, "--media")
    ctype, category = media_category(path)
    init = cl.json("POST", "media/upload/initialize",
                   body={"media_type": ctype, "total_bytes": size, "media_category": category})
    media_id = (init.get("data") or {}).get("id")
    if not media_id:
        raise c.ApiError("X did not return a media id.")
    with open(path, "rb") as handle:
        index = 0
        while True:
            blob = handle.read(CHUNK)
            if not blob:
                break
            body, content_type = c.multipart_form({"segment_index": index},
                                                  {"media": (os.path.basename(path), blob, ctype)})
            cl.request("POST", cl.url("media/upload/%s/append" % media_id), body, {"Content-Type": content_type})
            index += 1
    c.log("uploaded %s in %d part(s)" % (os.path.basename(path), index))
    final = cl.json("POST", "media/upload/%s/finalize" % media_id)
    info = (final.get("data") or {}).get("processing_info")
    deadline = time.time() + timeout
    while info and info.get("state") in ("pending", "in_progress"):
        if time.time() >= deadline:
            raise c.ApiError("media %s still processing after %ds." % (media_id, timeout))
        time.sleep(min(int(info.get("check_after_secs") or 3), 10))
        status = cl.json("GET", "media/upload", {"command": "STATUS", "media_id": media_id})
        info = (status.get("data") or {}).get("processing_info")
        c.log("media %s: %s" % (media_id, info and info.get("state")))
    if info and info.get("state") == "failed":
        raise c.ApiError("X could not process %s: %s" % (path, info.get("error")))
    return media_id


def create_post(cl, text, media_ids=None, reply_to=None):
    body = {"text": text}
    if media_ids:
        body["media"] = {"media_ids": media_ids}
    if reply_to:
        body["reply"] = {"in_reply_to_tweet_id": reply_to}
    return (cl.json("POST", "tweets", body=body).get("data") or {})


def validate_media(paths):
    videos = [p for p in paths if c.guess_type(p).startswith("video/") or p.lower().endswith(".gif")]
    if len(paths) > 4 or (videos and len(paths) > 1):
        c.die("a post takes up to 4 images, or 1 video or GIF.")
    for p in paths:
        c.require_file(p, "--media")


# ---------------------------------------------------------------- commands

def cmd_check(cl, args):
    c.out(cl.json("GET", "users/me", {"user.fields": "username,name,public_metrics,verified_type"}).get("data"))


def cmd_post(cl, args):
    text = c.read_text(args.text, args.text_file, "text")
    check_text(text, args.long)
    media = args.media or []
    validate_media(media)
    plan = {"action": "reply on X" if args.reply_to else "post on X", "text": text, "media": media,
            "reply_to": args.reply_to, "estimated_cost_usd": cost([text]),
            "cost_note": "Estimate. Links raise the per-post price. Check developer.x.com for current rates."}
    enforce_budget(plan, plan["estimated_cost_usd"])
    if not args.confirm:
        c.dry_run(plan)
        return
    media_ids = [upload_media(cl, p, args.timeout) for p in media]
    data = create_post(cl, text, media_ids, args.reply_to)
    record_spend(plan["estimated_cost_usd"], [data.get("id")])
    c.out({"posted": True, "id": data.get("id"), "url": "https://x.com/i/status/%s" % data.get("id")})


def parse_thread(path):
    with open(path, "r", encoding="utf-8") as handle:
        raw = handle.read()
    folder = os.path.dirname(os.path.abspath(path))
    posts = []
    for chunk in re.split(r"^\s*---\s*$", raw, flags=re.M):
        media = [m if os.path.isabs(m) else os.path.join(folder, m) for m in MEDIA_RE.findall(chunk)]
        text = MEDIA_RE.sub("", chunk).strip()
        if text or media:
            posts.append({"text": text, "media": media})
    return posts


def cmd_thread(cl, args):
    posts = parse_thread(args.file)
    if len(posts) < 2:
        c.die("a thread needs at least two posts separated by a line of ---.")
    for i, p in enumerate(posts, 1):
        if not p["text"]:
            c.die("post %d has media but no text." % i)
        check_text(p["text"], args.long)
        validate_media(p["media"])
    plan = {"action": "thread on X", "posts": posts, "count": len(posts),
            "estimated_cost_usd": cost([p["text"] for p in posts]),
            "cost_note": "Estimate. Each post in a thread is billed as a post."}
    enforce_budget(plan, plan["estimated_cost_usd"])
    if not args.confirm:
        c.dry_run(plan)
        return
    previous = args.reply_to
    ids = []
    try:
        for i, p in enumerate(posts, 1):
            media_ids = [upload_media(cl, m, args.timeout) for m in p["media"]]
            data = create_post(cl, p["text"], media_ids, previous)
            previous = data.get("id")
            ids.append(previous)
            c.log("posted %d/%d: %s" % (i, len(posts), previous))
    finally:
        if ids:
            record_spend(cost([p["text"] for p in posts[:len(ids)]]), ids)
    c.out({"posted": True, "ids": ids, "url": "https://x.com/i/status/%s" % ids[0]})


def me_id(cl):
    return cl.json("GET", "users/me").get("data", {}).get("id")


def cmd_recent(cl, args):
    params = {"max_results": max(5, min(args.n, 100)), "tweet.fields": TWEET_FIELDS, "exclude": "replies,retweets"}
    c.out(cl.json("GET", "users/%s/tweets" % me_id(cl), params))


def cmd_metrics(cl, args):
    c.out(cl.json("GET", "tweets", {"ids": args.ids, "tweet.fields": TWEET_FIELDS}))


def cmd_mentions(cl, args):
    params = {"max_results": max(5, min(args.n, 100)), "tweet.fields": "created_at,author_id,public_metrics",
              "expansions": "author_id", "user.fields": "username"}
    c.out(cl.json("GET", "users/%s/mentions" % me_id(cl), params))


def recent_normalized(n=10):
    cl = client()
    params = {"max_results": max(5, min(n, 100)), "tweet.fields": TWEET_FIELDS, "exclude": "replies,retweets"}
    rows = []
    for t in cl.json("GET", "users/%s/tweets" % me_id(cl), params).get("data", []):
        m = t.get("public_metrics") or {}
        rows.append({
            "platform": "x", "id": t.get("id"), "title": (t.get("text") or "")[:80],
            "url": "https://x.com/i/status/%s" % t.get("id"), "created": t.get("created_at"),
            "views": m.get("impression_count"), "likes": m.get("like_count"),
            "comments": m.get("reply_count"), "shares": (m.get("retweet_count") or 0) + (m.get("quote_count") or 0),
            "saves": m.get("bookmark_count"),
        })
    return rows


def build_parser():
    parser = argparse.ArgumentParser(prog="x.py", description="henri-gram X helper. Writes are dry runs unless --confirm.")
    c.add_env_arg(parser)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="account and follower numbers").set_defaults(func=cmd_check)

    po = sub.add_parser("post", help="one post, optionally with media or as a reply")
    po.add_argument("--text")
    po.add_argument("--text-file")
    po.add_argument("--media", action="append", help="file to attach, repeat for up to 4 images")
    po.add_argument("--reply-to", help="post id to reply to")
    po.add_argument("--long", action="store_true", help="allow over 280 characters (Premium accounts)")
    po.add_argument("--timeout", type=int, default=300)
    po.add_argument("--confirm", action="store_true")
    po.set_defaults(func=cmd_post)

    th = sub.add_parser("thread", help="post a thread from a markdown file split by ---")
    th.add_argument("--file", required=True)
    th.add_argument("--reply-to", help="attach the thread under an existing post")
    th.add_argument("--long", action="store_true")
    th.add_argument("--timeout", type=int, default=300)
    th.add_argument("--confirm", action="store_true")
    th.set_defaults(func=cmd_thread)

    rc = sub.add_parser("recent", help="recent posts with numbers")
    rc.add_argument("--n", type=int, default=10)
    rc.set_defaults(func=cmd_recent)

    me = sub.add_parser("metrics", help="numbers for specific posts")
    me.add_argument("--ids", required=True)
    me.set_defaults(func=cmd_metrics)

    mn = sub.add_parser("mentions", help="recent mentions to reply to")
    mn.add_argument("--n", type=int, default=20)
    mn.set_defaults(func=cmd_mentions)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    c.load_env(args.env_file)
    try:
        args.func(client(), args)
    except c.ApiError as exc:
        c.die(str(exc))


if __name__ == "__main__":
    main()
