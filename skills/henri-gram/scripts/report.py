#!/usr/bin/env python3
"""One growth report across every connected platform.

  python report.py                 # JSON: recent posts per platform, ranked
  python report.py --n 20 --md     # the same as a markdown table

Platforms that are not connected are listed and skipped. Read only.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as c  # noqa: E402


def connected(platform):
    if platform == "instagram":
        return bool(os.environ.get("IG_ACCESS_TOKEN", "").strip() and os.environ.get("IG_USER_ID", "").strip())
    return bool(os.environ.get(c.ENV_TOKEN[platform], "").strip() or c.read_store().get(platform))


def instagram_rows(n):
    import ig
    cl = ig.Client()
    fields = "id,caption,media_product_type,permalink,timestamp,like_count,comments_count"
    rows = []
    for m in cl.call("GET", cl.user_id + "/media", {"fields": fields, "limit": n}).get("data", []):
        row = {"platform": "instagram", "id": m.get("id"), "title": (m.get("caption") or "")[:80],
               "url": m.get("permalink"), "created": m.get("timestamp"), "views": None,
               "likes": m.get("like_count"), "comments": m.get("comments_count"), "shares": None, "saves": None}
        try:
            data = cl.call("GET", m["id"] + "/insights", {"metric": "reach,views,shares,saved"}).get("data", [])
            values = {d["name"]: (d.get("values") or [{}])[0].get("value") for d in data}
            row.update({"views": values.get("views") or values.get("reach"), "shares": values.get("shares"),
                        "saves": values.get("saved")})
        except ig.ApiError:
            pass
        rows.append(row)
    return rows


def fetch(platform, n):
    if platform == "instagram":
        return instagram_rows(n)
    module = {"tiktok": "tiktok", "x": "x", "youtube": "yt"}[platform]
    return __import__(module).recent_normalized(n)


def score(row):
    """Engagement per view. Shares and saves weigh most: they show the content itself worked."""
    views = row.get("views") or 0
    if not views:
        return None
    weight = (row.get("likes") or 0) + 2 * (row.get("comments") or 0) + 3 * (row.get("shares") or 0) \
        + 3 * (row.get("saves") or 0)
    return round(weight / float(views), 4)


def summarize(rows):
    for row in rows:
        row["engagement"] = score(row)
    ranked = sorted(rows, key=lambda r: (r.get("views") or 0), reverse=True)
    total_views = sum(r.get("views") or 0 for r in rows)
    return {
        "posts": len(rows),
        "total_views": total_views,
        "top_by_views": ranked[:3],
        "bottom_by_views": ranked[-3:] if len(ranked) > 3 else [],
        "small_sample": len(rows) < 10,
    }


def markdown(report):
    lines = ["# Growth report", ""]
    for platform, block in report.items():
        lines.append("## %s" % platform)
        if isinstance(block, str):
            lines.extend([block, ""])
            continue
        lines.append("%d posts, %s total views%s" % (block["posts"], block["total_views"],
                                                   " (small sample, read with care)" if block["small_sample"] else ""))
        lines.extend(["", "| | Post | Views | Likes | Comments | Shares | Saves | Engagement |",
                      "|---|---|---|---|---|---|---|---|"])
        for label, key in (("top", "top_by_views"), ("bottom", "bottom_by_views")):
            for r in block[key]:
                title = (r.get("title") or "").replace("|", "/").replace("\n", " ")
                lines.append("| %s | [%s](%s) | %s | %s | %s | %s | %s | %s |" % (
                    label, title or r.get("id"), r.get("url"), r.get("views"), r.get("likes"), r.get("comments"),
                    r.get("shares"), r.get("saves"), r.get("engagement")))
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Growth report across connected platforms. Read only.")
    c.add_env_arg(parser)
    parser.add_argument("--n", type=int, default=10, help="recent posts per platform")
    parser.add_argument("--platform", action="append", choices=["instagram", "tiktok", "x", "youtube"])
    parser.add_argument("--md", action="store_true", help="print markdown instead of JSON")
    args = parser.parse_args(argv)
    c.load_env(args.env_file)

    report = {}
    for platform in args.platform or ["instagram", "tiktok", "x", "youtube"]:
        if not connected(platform):
            report[platform] = "not connected"
            continue
        try:
            report[platform] = summarize(fetch(platform, args.n))
        except SystemExit:
            report[platform] = "error: see the message above"
        except Exception as exc:  # one platform failing should not sink the report
            report[platform] = "error: %s" % exc
    print(markdown(report)) if args.md else c.out(report)


if __name__ == "__main__":
    main()
