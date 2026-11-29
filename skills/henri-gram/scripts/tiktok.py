#!/usr/bin/env python3
"""henri-gram TikTok helper (official Content Posting API and Display API).

Two ways to post:
  inbox   (default) Uploads the video to the creator's TikTok inbox as a draft.
          They finish the caption, sound and privacy in the TikTok app.
          Works on an unaudited app, so this is the free path.
  direct  Publishes straight to the profile. Until TikTok audits the app,
          direct posts must be SELF_ONLY on a private account, max 5 users a day.

  python tiktok.py check
  python tiktok.py creator
  python tiktok.py upload --video reel.mp4                          # dry run, inbox
  python tiktok.py upload --video reel.mp4 --confirm
  python tiktok.py upload --video reel.mp4 --mode direct --title-file caption.txt --privacy SELF_ONLY --confirm
  python tiktok.py photos --image-url https://... --image-url https://... --title "..." --confirm
  python tiktok.py status --publish-id <id>
  python tiktok.py recent --n 20
  python tiktok.py stats --ids id1,id2

Writes are dry runs unless --confirm is passed. Connect first with: python auth.py tiktok
TikTok's API has no endpoint for replying to comments, so replies happen in the app.
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as c  # noqa: E402

BASE = "https://open.tiktokapis.com/v2"
ALLOWED = ("open.tiktokapis.com", "tiktokapis.com")
MB = 1024 * 1024
SINGLE_CHUNK_MAX = 64 * MB
CHUNK = 10 * MB
TITLE_MAX = 2200
VIDEO_FIELDS = "id,title,video_description,create_time,share_url,duration,view_count,like_count,comment_count,share_count"
PRIVACY = ("SELF_ONLY", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "PUBLIC_TO_EVERYONE")
TERMINAL = {"inbox": ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"), "direct": ("PUBLISH_COMPLETE",)}


def client():
    return c.Client("tiktok", BASE, ALLOWED)


def call(cl, method, path, params=None, body=None):
    """TikTok wraps every reply in {data, error}. error.code is 'ok' on success."""
    try:
        reply = cl.json(method, path, params, body)
    except c.ApiError as exc:
        hint = ""
        if "unaudited_client_can_only_post_to_private_accounts" in str(exc):
            hint = (" The app is not audited yet: set the TikTok account to private and use "
                    "--privacy SELF_ONLY, or use the default inbox mode.")
        raise c.ApiError(str(exc) + hint)
    err = reply.get("error") or {}
    if err.get("code") not in (None, "", "ok"):
        raise c.ApiError("TikTok %s: %s (log_id %s)" % (err.get("code"), err.get("message"), err.get("log_id")))
    return reply.get("data") or {}


def chunk_plan(size):
    """TikTok rule: one chunk up to 64 MB, else 5 to 64 MB chunks with the remainder in the last one."""
    if size <= SINGLE_CHUNK_MAX:
        return size, 1
    return CHUNK, size // CHUNK


def put_chunks(cl, upload_url, path, size, chunk_size, count):
    ctype = c.guess_type(path)
    with open(path, "rb") as handle:
        for index in range(count):
            start = index * chunk_size
            end = size - 1 if index == count - 1 else start + chunk_size - 1
            handle.seek(start)
            blob = handle.read(end - start + 1)
            headers = {
                "Content-Type": ctype,
                "Content-Length": str(len(blob)),
                "Content-Range": "bytes %d-%d/%d" % (start, end, size),
            }
            status, _, _ = cl.request("PUT", upload_url, blob, headers, auth=False, timeout=600)
            c.log("chunk %d/%d uploaded (HTTP %s)" % (index + 1, count, status))


def wait_status(cl, publish_id, mode, timeout):
    deadline = time.time() + timeout
    while True:
        data = call(cl, "POST", "post/publish/status/fetch/", body={"publish_id": publish_id})
        state = data.get("status")
        c.log("publish %s: %s" % (publish_id, state))
        if state in TERMINAL[mode]:
            return data
        if state == "FAILED":
            raise c.ApiError("TikTok rejected the post: %s" % data.get("fail_reason"))
        if time.time() >= deadline:
            raise c.ApiError("still processing after %ds. Check later: tiktok.py status --publish-id %s"
                             % (timeout, publish_id))
        time.sleep(3)


# ---------------------------------------------------------------- commands

def cmd_check(cl, args):
    fields = "open_id,display_name,username,follower_count,following_count,likes_count,video_count"
    c.out(call(cl, "GET", "user/info/", {"fields": fields}).get("user", {}))


def cmd_creator(cl, args):
    c.out(call(cl, "POST", "post/publish/creator_info/query/", body={}))


def source_info(args):
    if args.video_url:
        if not args.video_url.startswith("https://"):
            c.die("--video-url must be https on a domain verified in the TikTok developer app.")
        return {"source": "PULL_FROM_URL", "video_url": args.video_url}, None
    size = c.require_file(args.video)
    chunk_size, count = chunk_plan(size)
    return {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk_size,
            "total_chunk_count": count}, (size, chunk_size, count)


def cmd_upload(cl, args):
    if bool(args.video) == bool(args.video_url):
        c.die("give exactly one of --video (local file) or --video-url.")
    source, chunks = source_info(args)
    plan = {"action": "send to TikTok inbox as a draft" if args.mode == "inbox" else "publish to TikTok"}

    if args.mode == "inbox":
        path = "post/publish/inbox/video/init/"
        body = {"source_info": source}
        plan["note_after"] = "The creator gets a TikTok notification and finishes the post in the app."
    else:
        title = c.read_text(args.title, args.title_file, "title")
        if len(title) > TITLE_MAX:
            c.die("caption is %d characters. TikTok allows %d." % (len(title), TITLE_MAX))
        creator = call(cl, "POST", "post/publish/creator_info/query/", body={})
        options = creator.get("privacy_level_options") or []
        if options and args.privacy not in options:
            c.die("privacy %s is not available for this creator. Options: %s. An unaudited app only allows "
                  "SELF_ONLY." % (args.privacy, ", ".join(options)))
        max_sec = creator.get("max_video_post_duration_sec")
        post_info = {
            "title": title,
            "privacy_level": args.privacy,
            "disable_comment": args.no_comments or bool(creator.get("comment_disabled")),
            "disable_duet": args.no_duet or bool(creator.get("duet_disabled")),
            "disable_stitch": args.no_stitch or bool(creator.get("stitch_disabled")),
            "brand_content_toggle": args.paid_partnership,
            "brand_organic_toggle": args.promotes_own_brand,
            "is_aigc": args.ai_generated,
        }
        if args.cover_ms is not None:
            post_info["video_cover_timestamp_ms"] = args.cover_ms
        path = "post/publish/video/init/"
        body = {"post_info": post_info, "source_info": source}
        plan.update({"creator": creator.get("creator_nickname") or creator.get("creator_username"),
                     "max_video_seconds": max_sec})
        if args.privacy == "SELF_ONLY":
            plan["note_after"] = "Posted as private (SELF_ONLY). Change visibility in the TikTok app."

    plan.update({"endpoint": cl.url(path), "payload": body})
    if chunks:
        plan["file"] = {"path": args.video, "bytes": chunks[0], "chunks": chunks[2]}
    if not args.confirm:
        c.dry_run(plan)
        return

    data = call(cl, "POST", path, body=body)
    publish_id = data.get("publish_id")
    if not publish_id:
        c.die("TikTok did not return a publish_id.")
    c.log("publish_id %s" % publish_id)
    if chunks:
        upload_url = data.get("upload_url")
        if not upload_url:
            c.die("TikTok did not return an upload_url.")
        put_chunks(cl, upload_url, args.video, *chunks)
    result = wait_status(cl, publish_id, args.mode, args.timeout)
    c.out({"done": True, "mode": args.mode, "publish_id": publish_id, "status": result.get("status"),
           "post_ids": result.get("publicaly_available_post_id") or result.get("publicly_available_post_id")})


def cmd_photos(cl, args):
    urls = args.image_url or []
    if not 1 <= len(urls) <= 35:
        c.die("give 1 to 35 --image-url values (public https, on a domain verified in the TikTok app).")
    if any(not u.startswith("https://") for u in urls):
        c.die("every --image-url must be https.")
    title = c.read_text(args.title, args.title_file, "title")
    body = {
        "media_type": "PHOTO",
        "post_mode": "MEDIA_UPLOAD" if args.mode == "inbox" else "DIRECT_POST",
        "post_info": {"title": title[:90], "description": c.read_text(args.description, None, "description")},
        "source_info": {"source": "PULL_FROM_URL", "photo_images": urls, "photo_cover_index": args.cover_index},
    }
    if args.mode == "direct":
        body["post_info"].update({"privacy_level": args.privacy, "disable_comment": args.no_comments,
                                  "auto_add_music": True})
    plan = {"action": "photo carousel to TikTok " + args.mode, "endpoint": cl.url("post/publish/content/init/"),
            "payload": body}
    if not args.confirm:
        c.dry_run(plan)
        return
    data = call(cl, "POST", "post/publish/content/init/", body=body)
    publish_id = data.get("publish_id")
    result = wait_status(cl, publish_id, args.mode, args.timeout)
    c.out({"done": True, "publish_id": publish_id, "status": result.get("status")})


def cmd_status(cl, args):
    c.out(call(cl, "POST", "post/publish/status/fetch/", body={"publish_id": args.publish_id}))


def cmd_recent(cl, args):
    c.out(call(cl, "POST", "video/list/", {"fields": VIDEO_FIELDS}, {"max_count": min(args.n, 20)}))


def cmd_stats(cl, args):
    ids = [i.strip() for i in args.ids.split(",") if i.strip()]
    c.out(call(cl, "POST", "video/query/", {"fields": VIDEO_FIELDS}, {"filters": {"video_ids": ids[:20]}}))


def recent_normalized(n=10):
    """Used by report.py. Returns a list of posts in the shared report shape."""
    data = call(client(), "POST", "video/list/", {"fields": VIDEO_FIELDS}, {"max_count": min(n, 20)})
    rows = []
    for v in data.get("videos", []):
        rows.append({
            "platform": "tiktok", "id": v.get("id"), "title": (v.get("title") or v.get("video_description") or "")[:80],
            "url": v.get("share_url"), "created": v.get("create_time"),
            "views": v.get("view_count"), "likes": v.get("like_count"),
            "comments": v.get("comment_count"), "shares": v.get("share_count"), "saves": None,
        })
    return rows


def build_parser():
    parser = argparse.ArgumentParser(prog="tiktok.py", description=__doc__.split("\n\n")[0])
    c.add_env_arg(parser)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="account and follower numbers").set_defaults(func=cmd_check)
    sub.add_parser("creator", help="privacy options and limits for posting").set_defaults(func=cmd_creator)

    up = sub.add_parser("upload", help="post a video to the inbox (default) or directly")
    up.add_argument("--video", help="local MP4 file")
    up.add_argument("--video-url", help="https URL on a verified domain, instead of a file")
    up.add_argument("--mode", choices=["inbox", "direct"], default="inbox")
    up.add_argument("--title", help="caption for direct posts")
    up.add_argument("--title-file")
    up.add_argument("--privacy", choices=PRIVACY, default="SELF_ONLY")
    up.add_argument("--no-comments", action="store_true")
    up.add_argument("--no-duet", action="store_true")
    up.add_argument("--no-stitch", action="store_true")
    up.add_argument("--paid-partnership", action="store_true", help="branded content for a third party")
    up.add_argument("--promotes-own-brand", action="store_true")
    up.add_argument("--ai-generated", action="store_true", help="label the video as AI-generated")
    up.add_argument("--cover-ms", type=int, help="cover frame in milliseconds")
    up.add_argument("--timeout", type=int, default=600)
    up.add_argument("--confirm", action="store_true")
    up.set_defaults(func=cmd_upload)

    ph = sub.add_parser("photos", help="photo carousel from public image URLs")
    ph.add_argument("--image-url", action="append")
    ph.add_argument("--title")
    ph.add_argument("--title-file")
    ph.add_argument("--description")
    ph.add_argument("--cover-index", type=int, default=0)
    ph.add_argument("--mode", choices=["inbox", "direct"], default="inbox")
    ph.add_argument("--privacy", choices=PRIVACY, default="SELF_ONLY")
    ph.add_argument("--no-comments", action="store_true")
    ph.add_argument("--timeout", type=int, default=300)
    ph.add_argument("--confirm", action="store_true")
    ph.set_defaults(func=cmd_photos)

    st = sub.add_parser("status", help="status of a publish_id")
    st.add_argument("--publish-id", required=True)
    st.set_defaults(func=cmd_status)

    rc = sub.add_parser("recent", help="recent videos with numbers")
    rc.add_argument("--n", type=int, default=10)
    rc.set_defaults(func=cmd_recent)

    sq = sub.add_parser("stats", help="numbers for specific video ids")
    sq.add_argument("--ids", required=True, help="comma separated, max 20")
    sq.set_defaults(func=cmd_stats)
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
