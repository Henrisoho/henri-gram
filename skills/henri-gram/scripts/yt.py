#!/usr/bin/env python3
"""henri-gram YouTube helper, official YouTube Data API v3 and Analytics API.

Long-form videos and Shorts use the same upload. The default privacy is
private, so a video can be checked on YouTube before anyone sees it.

  python yt.py check
  python yt.py upload --video final.mp4 --title-file title.txt --description-file description.md \
      --chapters-file chapters.txt --thumbnail thumb.png --captions captions.srt   # dry run
  python yt.py upload ... --privacy unlisted --confirm
  python yt.py upload ... --privacy private --publish-at 2026-12-01T15:00:00Z --confirm
  python yt.py upload --video short.mp4 --title "..." --short --confirm
  python yt.py thumbnail --video-id <id> --image thumb.png --confirm
  python yt.py captions --video-id <id> --file captions.srt --lang en --confirm
  python yt.py set-privacy --video-id <id> --privacy public --confirm
  python yt.py recent --n 10
  python yt.py analytics --days 28
  python yt.py comments --video-id <id>
  python yt.py reply --comment <id> --text "..." --confirm

Writes are dry runs unless --confirm is passed. Connect first with: python auth.py youtube
"""

import argparse
import datetime
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as c  # noqa: E402

BASE = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3"
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2"
ALLOWED = ("www.googleapis.com", "youtube.googleapis.com", "youtubeanalytics.googleapis.com")
CHUNK = 32 * 256 * 1024  # 8 MiB, a multiple of 256 KiB as YouTube requires
TITLE_MAX = 100
DESC_MAX_BYTES = 5000
TAGS_MAX = 500
THUMB_MAX = 2 * 1024 * 1024
STAMP = re.compile(r"^\s*((?:\d{1,2}:)?\d{1,2}:\d{2})\s+(.+)$")


def client():
    return c.Client("youtube", BASE, ALLOWED)


def upload_base():
    return (c.test_base() + "/upload") if c.test_base() else UPLOAD


def analytics_base():
    return (c.test_base() + "/analytics") if c.test_base() else ANALYTICS


def header(headers, name):
    for key, value in headers.items():
        if key.lower() == name.lower():
            return value
    return None


def seconds(stamp):
    total = 0
    for part in stamp.split(":"):
        total = total * 60 + int(part)
    return total


def read_chapters(path):
    """YouTube chapters: first at 0:00, at least three, each at least ten seconds long."""
    with open(path, "r", encoding="utf-8") as handle:
        lines = [l.rstrip() for l in handle if l.strip()]
    marks = []
    for line in lines:
        match = STAMP.match(line)
        if not match:
            c.die("chapter line is not 'MM:SS Title': %r" % line)
        marks.append((seconds(match.group(1)), line.strip()))
    if len(marks) < 3:
        c.die("YouTube needs at least 3 chapters.")
    if marks[0][0] != 0:
        c.die("the first chapter must start at 0:00.")
    for (a, _), (b, line) in zip(marks, marks[1:]):
        if b - a < 10:
            c.die("chapters must be at least 10 seconds apart: %r" % line)
    return "\n".join(line for _, line in marks)


def build_metadata(args):
    title = c.read_text(args.title, args.title_file, "title")
    description = c.read_text(args.description, args.description_file, "description")
    if args.short and "#shorts" not in (title + " " + description).lower():
        description = (description + "\n\n#Shorts").strip()
    if args.chapters_file:
        description = (description + "\n\nChapters\n" + read_chapters(args.chapters_file)).strip()
    if not title:
        c.die("a title is required.")
    if len(title) > TITLE_MAX:
        c.die("title is %d characters. YouTube allows %d." % (len(title), TITLE_MAX))
    if "<" in title + description or ">" in title + description:
        c.die("YouTube does not allow < or > in titles or descriptions.")
    if len(description.encode("utf-8")) > DESC_MAX_BYTES:
        c.die("description is over %d bytes." % DESC_MAX_BYTES)
    tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
    if sum(len(t) + 1 for t in tags) > TAGS_MAX:
        c.die("tags add up to more than %d characters." % TAGS_MAX)
    if args.publish_at and args.privacy != "private":
        c.die("--publish-at needs --privacy private. YouTube flips it to public at that time.")
    status = {
        "privacyStatus": args.privacy,
        "selfDeclaredMadeForKids": args.made_for_kids,
        "containsSyntheticMedia": args.synthetic,
        "embeddable": True,
    }
    if args.publish_at:
        status["publishAt"] = args.publish_at
    snippet = {"title": title, "description": description, "categoryId": args.category,
               "defaultLanguage": args.lang, "defaultAudioLanguage": args.lang}
    if tags:
        snippet["tags"] = tags
    return {"snippet": snippet, "status": status}


def resumable_upload(cl, path, metadata, notify):
    size = c.require_file(path)
    ctype = c.guess_type(path)
    params = {"uploadType": "resumable", "part": "snippet,status", "notifySubscribers": str(notify).lower()}
    start_url = cl.url("videos", params, base=upload_base())
    headers = {"Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Length": str(size),
               "X-Upload-Content-Type": ctype}
    _, resp_headers, _ = cl.request("POST", start_url, json.dumps(metadata).encode("utf-8"), headers)
    session = header(resp_headers, "Location")
    if not session:
        raise c.ApiError("YouTube did not return an upload session URL.")
    offset = 0
    with open(path, "rb") as handle:
        while offset < size:
            handle.seek(offset)
            blob = handle.read(CHUNK)
            end = offset + len(blob) - 1
            status, resp_headers, raw = cl.request(
                "PUT", session, blob,
                {"Content-Type": ctype, "Content-Length": str(len(blob)),
                 "Content-Range": "bytes %d-%d/%d" % (offset, end, size)},
                timeout=900)
            if status == 308:
                received = header(resp_headers, "Range")
                offset = int(received.split("-")[1]) + 1 if received else offset
                c.log("uploaded %d%%" % (offset * 100 // size))
                continue
            return json.loads(raw.decode("utf-8") or "{}")
    raise c.ApiError("upload ended without a video resource.")


def set_thumbnail(cl, video_id, image):
    size = c.require_file(image, "--thumbnail")
    if size > THUMB_MAX:
        c.die("thumbnail is over 2 MB. Export a smaller PNG or a JPG at 1280x720.")
    with open(image, "rb") as handle:
        blob = handle.read()
    url = cl.url("thumbnails/set", {"videoId": video_id, "uploadType": "media"}, base=upload_base())
    _, _, raw = cl.request("POST", url, blob, {"Content-Type": c.guess_type(image)})
    return json.loads(raw.decode("utf-8") or "{}")


def upload_captions(cl, video_id, path, lang, name):
    c.require_file(path, "--captions")
    with open(path, "rb") as handle:
        blob = handle.read()
    meta = json.dumps({"snippet": {"videoId": video_id, "language": lang, "name": name, "isDraft": False}})
    boundary = "henrigram" + os.urandom(8).hex()
    body = b"\r\n".join([
        b"--" + boundary.encode(), b"Content-Type: application/json; charset=UTF-8", b"", meta.encode("utf-8"),
        b"--" + boundary.encode(), b"Content-Type: application/octet-stream", b"", blob,
        b"--" + boundary.encode() + b"--", b"",
    ])
    url = cl.url("captions", {"part": "snippet", "uploadType": "multipart"}, base=upload_base())
    _, _, raw = cl.request("POST", url, body, {"Content-Type": "multipart/related; boundary=" + boundary})
    return json.loads(raw.decode("utf-8") or "{}")


# ---------------------------------------------------------------- commands

def cmd_check(cl, args):
    data = cl.json("GET", "channels", {"part": "snippet,statistics", "mine": "true"})
    items = data.get("items") or []
    if not items:
        c.die("this Google account has no YouTube channel.")
    ch = items[0]
    c.out({"id": ch.get("id"), "title": ch["snippet"].get("title"), "custom_url": ch["snippet"].get("customUrl"),
           "statistics": ch.get("statistics")})


def cmd_upload(cl, args):
    size = c.require_file(args.video)
    metadata = build_metadata(args)
    for label, path in (("--thumbnail", args.thumbnail), ("--captions", args.captions)):
        if path:
            c.require_file(path, label)
    plan = {
        "action": "upload a YouTube Short" if args.short else "upload a YouTube video",
        "file": {"path": args.video, "megabytes": round(size / 1048576.0, 1)},
        "metadata": metadata,
        "thumbnail": args.thumbnail, "captions": args.captions, "playlist": args.playlist,
        "notify_subscribers": args.notify,
        "quota_note": "An upload costs far more API quota than a read. Default projects get a small daily allowance.",
    }
    if not args.confirm:
        c.dry_run(plan)
        return
    video = resumable_upload(cl, args.video, metadata, args.notify)
    video_id = video.get("id")
    if not video_id:
        c.die("YouTube did not return a video id.")
    result = {"uploaded": True, "id": video_id, "url": "https://youtu.be/%s" % video_id,
              "studio": "https://studio.youtube.com/video/%s/edit" % video_id,
              "privacy_requested": args.privacy,
              "privacy_actual": (video.get("status") or {}).get("privacyStatus")}
    if result["privacy_actual"] and result["privacy_actual"] != args.privacy:
        result["warning"] = ("YouTube set this video to %s, not %s. Uploads from an unverified API project can be "
                             "locked to private. See references/platforms/youtube.md." % (
                                 result["privacy_actual"], args.privacy))
    extras = {}
    if args.thumbnail:
        try:
            set_thumbnail(cl, video_id, args.thumbnail)
            extras["thumbnail"] = "set"
        except c.ApiError as exc:
            extras["thumbnail"] = "failed: %s (custom thumbnails need a phone-verified channel)" % exc
    if args.captions:
        try:
            upload_captions(cl, video_id, args.captions, args.lang, args.captions_name)
            extras["captions"] = "uploaded"
        except c.ApiError as exc:
            extras["captions"] = "failed: %s" % exc
    if args.playlist:
        try:
            cl.json("POST", "playlistItems", {"part": "snippet"},
                    {"snippet": {"playlistId": args.playlist, "resourceId": {"kind": "youtube#video", "videoId": video_id}}})
            extras["playlist"] = "added"
        except c.ApiError as exc:
            extras["playlist"] = "failed: %s" % exc
    result.update(extras)
    c.out(result)


def cmd_thumbnail(cl, args):
    c.require_file(args.image, "--image")
    if not args.confirm:
        c.dry_run({"action": "set thumbnail", "video_id": args.video_id, "image": args.image})
        return
    c.out(set_thumbnail(cl, args.video_id, args.image))


def cmd_captions(cl, args):
    c.require_file(args.file, "--file")
    if not args.confirm:
        c.dry_run({"action": "upload captions", "video_id": args.video_id, "file": args.file, "language": args.lang})
        return
    c.out(upload_captions(cl, args.video_id, args.file, args.lang, args.name))


def cmd_set_privacy(cl, args):
    current = cl.json("GET", "videos", {"part": "status", "id": args.video_id}).get("items") or []
    if not current:
        c.die("video %s not found on this channel." % args.video_id)
    status = current[0]["status"]
    plan = {"action": "change privacy", "video_id": args.video_id, "from": status.get("privacyStatus"),
            "to": args.privacy}
    if not args.confirm:
        c.dry_run(plan)
        return
    status["privacyStatus"] = args.privacy
    if args.privacy != "private":
        status.pop("publishAt", None)
    c.out(cl.json("PUT", "videos", {"part": "status"}, {"id": args.video_id, "status": status}).get("status"))


def uploads(cl, n):
    ch = cl.json("GET", "channels", {"part": "contentDetails", "mine": "true"}).get("items") or []
    if not ch:
        return []
    playlist = ch[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    items = cl.json("GET", "playlistItems", {"part": "contentDetails", "playlistId": playlist,
                                              "maxResults": min(n, 50)}).get("items") or []
    ids = ",".join(i["contentDetails"]["videoId"] for i in items)
    if not ids:
        return []
    return cl.json("GET", "videos", {"part": "snippet,statistics,status,contentDetails", "id": ids}).get("items") or []


def cmd_recent(cl, args):
    rows = []
    for v in uploads(cl, args.n):
        rows.append({"id": v["id"], "title": v["snippet"]["title"], "published": v["snippet"].get("publishedAt"),
                     "privacy": v["status"].get("privacyStatus"), "duration": v["contentDetails"].get("duration"),
                     "statistics": v.get("statistics")})
    c.out(rows)


def cmd_analytics(cl, args):
    end = datetime.date.today()
    start = end - datetime.timedelta(days=args.days)
    params = {"ids": "channel==MINE", "startDate": start.isoformat(), "endDate": end.isoformat(),
              "metrics": args.metrics, "dimensions": "video", "sort": "-views", "maxResults": args.n}
    try:
        c.out(cl.json("GET", "reports", params, base=analytics_base()))
    except c.ApiError as exc:
        c.die("%s. Reconnect with python auth.py youtube if the analytics scope is missing." % exc)


def cmd_comments(cl, args):
    params = {"part": "snippet", "videoId": args.video_id, "maxResults": min(args.n, 100), "order": "time",
              "textFormat": "plainText"}
    rows = []
    for t in cl.json("GET", "commentThreads", params).get("items") or []:
        top = t["snippet"]["topLevelComment"]
        s = top["snippet"]
        rows.append({"comment_id": top["id"], "author": s.get("authorDisplayName"), "text": s.get("textDisplay"),
                     "likes": s.get("likeCount"), "replies": t["snippet"].get("totalReplyCount"),
                     "published": s.get("publishedAt")})
    c.out(rows)


def cmd_reply(cl, args):
    text = args.text.strip()
    if not text:
        c.die("--text is empty.")
    plan = {"action": "reply to YouTube comment", "comment": args.comment, "message": text}
    if not args.confirm:
        c.dry_run(plan)
        return
    data = cl.json("POST", "comments", {"part": "snippet"}, {"snippet": {"parentId": args.comment, "textOriginal": text}})
    c.out({"replied": True, "id": data.get("id")})


def recent_normalized(n=10):
    rows = []
    for v in uploads(client(), n):
        s = v.get("statistics") or {}
        rows.append({
            "platform": "youtube", "id": v["id"], "title": v["snippet"]["title"][:80],
            "url": "https://youtu.be/%s" % v["id"], "created": v["snippet"].get("publishedAt"),
            "views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
            "comments": int(s.get("commentCount", 0)), "shares": None, "saves": None,
        })
    return rows


def build_parser():
    parser = argparse.ArgumentParser(prog="yt.py", description="henri-gram YouTube helper. Writes are dry runs unless --confirm.")
    c.add_env_arg(parser)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="channel and subscriber numbers").set_defaults(func=cmd_check)

    up = sub.add_parser("upload", help="upload a long-form video or a Short")
    up.add_argument("--video", required=True)
    up.add_argument("--title")
    up.add_argument("--title-file")
    up.add_argument("--description")
    up.add_argument("--description-file")
    up.add_argument("--chapters-file", help="lines of 'MM:SS Title', appended to the description")
    up.add_argument("--tags", help="comma separated")
    up.add_argument("--category", default="22", help="22 People & Blogs, 27 Education, 28 Science & Tech")
    up.add_argument("--lang", default="en")
    up.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    up.add_argument("--publish-at", help="ISO 8601 time, with --privacy private, to schedule")
    up.add_argument("--made-for-kids", action="store_true")
    up.add_argument("--synthetic", action="store_true",
                    help="disclose realistic altered or synthetic content (YouTube policy)")
    up.add_argument("--short", action="store_true", help="vertical video under 3 minutes, adds #Shorts")
    up.add_argument("--thumbnail")
    up.add_argument("--captions", help=".srt or .vtt file")
    up.add_argument("--captions-name", default="")
    up.add_argument("--playlist", help="playlist id to add the video to")
    up.add_argument("--notify", action="store_true", help="notify subscribers (off by default)")
    up.add_argument("--confirm", action="store_true")
    up.set_defaults(func=cmd_upload)

    th = sub.add_parser("thumbnail", help="set a custom thumbnail")
    th.add_argument("--video-id", required=True)
    th.add_argument("--image", required=True)
    th.add_argument("--confirm", action="store_true")
    th.set_defaults(func=cmd_thumbnail)

    cp = sub.add_parser("captions", help="upload a caption track")
    cp.add_argument("--video-id", required=True)
    cp.add_argument("--file", required=True)
    cp.add_argument("--lang", default="en")
    cp.add_argument("--name", default="")
    cp.add_argument("--confirm", action="store_true")
    cp.set_defaults(func=cmd_captions)

    sp = sub.add_parser("set-privacy", help="make a video private, unlisted or public")
    sp.add_argument("--video-id", required=True)
    sp.add_argument("--privacy", choices=["private", "unlisted", "public"], required=True)
    sp.add_argument("--confirm", action="store_true")
    sp.set_defaults(func=cmd_set_privacy)

    rc = sub.add_parser("recent", help="recent uploads with numbers")
    rc.add_argument("--n", type=int, default=10)
    rc.set_defaults(func=cmd_recent)

    an = sub.add_parser("analytics", help="watch time and retention per video")
    an.add_argument("--days", type=int, default=28)
    an.add_argument("--n", type=int, default=10)
    an.add_argument("--metrics", default="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
                                         "likes,shares,subscribersGained")
    an.set_defaults(func=cmd_analytics)

    cm = sub.add_parser("comments", help="recent comments on a video")
    cm.add_argument("--video-id", required=True)
    cm.add_argument("--n", type=int, default=50)
    cm.set_defaults(func=cmd_comments)

    rp = sub.add_parser("reply", help="reply to a comment")
    rp.add_argument("--comment", required=True)
    rp.add_argument("--text", required=True)
    rp.add_argument("--confirm", action="store_true")
    rp.set_defaults(func=cmd_reply)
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
