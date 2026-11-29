#!/usr/bin/env python3
"""Search Openverse for openly licensed audio that allows commercial use.

Standard library only. No API key needed.

  python openverse_audio.py "short whoosh transition"
  python openverse_audio.py "soft click" --category sound_effect --max-seconds 3
  python openverse_audio.py "soft click" --download sfx --pick 1 --credits credits.md
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.openverse.org/v1/audio/"
USER_AGENT = "henri-gram/0.1 (open source skill; openverse audio search)"
MAX_DOWNLOAD_BYTES = 25 * 1024 * 1024
NO_GO = ("nc", "nd")  # non-commercial and no-derivatives licenses are skipped


def die(message):
    print("error: " + message, file=sys.stderr)
    sys.exit(1)


def fetch_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        die("Openverse returned HTTP %s. It rate-limits anonymous use, so wait and retry." % exc.code)
    except urllib.error.URLError as exc:
        die("network error: %s" % exc.reason)


def usable(license_code):
    parts = (license_code or "").lower().replace("_", "-").split("-")
    return not any(flag in parts for flag in NO_GO)


def credit_line(item):
    if item.get("attribution"):
        return item["attribution"]
    return '"%s" by %s, %s %s, %s' % (
        item.get("title") or "Untitled",
        item.get("creator") or "unknown",
        (item.get("license") or "").upper(),
        item.get("license_version") or "",
        item.get("foreign_landing_url") or item.get("url") or "",
    )


def search(query, category, max_seconds, count):
    params = {"q": query, "license_type": "commercial", "page_size": max(count * 3, 20)}
    if category:
        params["category"] = category
    data = fetch_json(API + "?" + urllib.parse.urlencode(params))
    results = []
    for item in data.get("results", []):
        if not usable(item.get("license")):
            continue
        seconds = (item.get("duration") or 0) / 1000.0
        if max_seconds and seconds and seconds > max_seconds:
            continue
        results.append({
            "id": item.get("id"),
            "title": item.get("title"),
            "creator": item.get("creator"),
            "seconds": round(seconds, 1) if seconds else None,
            "license": ("%s %s" % ((item.get("license") or "").upper(), item.get("license_version") or "")).strip(),
            "source": item.get("source"),
            "page": item.get("foreign_landing_url"),
            "file": item.get("url"),
            "filetype": item.get("filetype"),
            "credit": credit_line(item),
        })
        if len(results) >= count:
            break
    return results


def download(item, folder, credits_path):
    url = item.get("file") or ""
    if urllib.parse.urlparse(url).scheme != "https":
        die("refusing to download a non-https file: %s" % url)
    os.makedirs(folder, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", (item.get("title") or "sound").lower()).strip("-")[:40] or "sound"
    ext = (item.get("filetype") or "mp3").lower().lstrip(".")
    if not re.fullmatch(r"[a-z0-9]{2,5}", ext):
        ext = "mp3"
    path = os.path.join(folder, "%s-%s.%s" % (slug, (item.get("id") or "x")[:8], ext))
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=60) as response, open(path, "wb") as handle:
            total = 0
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_DOWNLOAD_BYTES:
                    handle.close()
                    os.remove(path)
                    die("file is larger than 25 MB, skipped.")
                handle.write(chunk)
    except urllib.error.URLError as exc:
        die("download failed: %s" % getattr(exc, "reason", exc))
    with open(credits_path, "a", encoding="utf-8") as handle:
        handle.write("- %s (file: %s)\n" % (item["credit"], os.path.basename(path)))
    return path


def main():
    parser = argparse.ArgumentParser(description="Find openly licensed audio that allows commercial use.")
    parser.add_argument("query")
    parser.add_argument("--category", choices=["sound_effect", "music", "podcast", "news", "audiobook", "pronunciation"])
    parser.add_argument("--max-seconds", type=float, default=0)
    parser.add_argument("--n", type=int, default=8, help="how many results to show")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--download", metavar="FOLDER", help="download one result into this folder")
    parser.add_argument("--pick", type=int, default=1, help="which result to download, starting at 1")
    parser.add_argument("--credits", default="credits.md", help="file to append the credit line to")
    args = parser.parse_args()

    results = search(args.query, args.category, args.max_seconds, args.n)
    if not results:
        die("no usable results. Try fewer or different words.")

    if args.download:
        if not 1 <= args.pick <= len(results):
            die("--pick must be between 1 and %d." % len(results))
        item = results[args.pick - 1]
        path = download(item, args.download, args.credits)
        print(json.dumps({"saved": path, "credit": item["credit"], "credits_file": args.credits}, indent=2))
        return

    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return

    for index, item in enumerate(results, 1):
        print("%d. %s (%s)" % (index, item["title"], item["license"]))
        print("   length: %s s   by: %s   from: %s" % (item["seconds"], item["creator"], item["source"]))
        print("   page: %s" % item["page"])
        print("   credit: %s" % item["credit"])


if __name__ == "__main__":
    main()
