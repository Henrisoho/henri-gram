#!/usr/bin/env python3
"""Approved-post queue: schedule posts on any platform, approve once, publish later.

TikTok and X have no scheduling in their APIs, and Instagram's is limited, so
henri-gram keeps its own small queue. Approval happens when a post is added:
the exact command and a fingerprint of every file are saved. At run time the
files must be unchanged, or the post is skipped.

  python postqueue.py add --at 2026-12-01T09:00 -- tiktok.py upload --video out/reel.mp4
  python postqueue.py add --at 2026-12-01T09:00 --approve -- tiktok.py upload --video out/reel.mp4
  python postqueue.py list
  python postqueue.py remove <id>
  python postqueue.py run-due                 # publish everything that is due
  python postqueue.py cron                    # print a crontab line that runs run-due every 15 minutes

Only the henri-gram platform scripts can be queued, never arbitrary commands.
"""

import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as c  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
WRITES = {
    "ig.py": ("reel", "publish", "reply"),
    "tiktok.py": ("upload", "photos"),
    "x.py": ("post", "thread"),
    "yt.py": ("upload", "thumbnail", "captions", "set-privacy", "reply"),
}


def queue_path():
    return os.path.join(os.path.dirname(c.token_file()) or ".", "queue.json")


def load():
    path = queue_path()
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def save(items):
    path = queue_path()
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(items, handle, indent=2)


def parse_time(value):
    value = value.strip().replace("Z", "+00:00")
    try:
        moment = datetime.datetime.fromisoformat(value)
    except ValueError:
        c.die("time must look like 2026-12-01T09:00 (local) or 2026-12-01T14:00Z.")
    if moment.tzinfo is None:
        moment = moment.astimezone()  # treat as local time
    return moment.astimezone(datetime.timezone.utc)


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def fingerprints(argv):
    files = {}
    for value in argv:
        if os.path.isfile(value):
            files[os.path.abspath(value)] = sha256(value)
    return files


def absolutize(argv):
    return [os.path.abspath(v) if os.path.isfile(v) else v for v in argv]


def run_script(argv, env_file, confirm):
    cmd = [sys.executable, os.path.join(HERE, argv[0]), "--env-file", env_file] + argv[1:]
    if confirm:
        cmd.append("--confirm")
    return subprocess.run(cmd, capture_output=True, text=True)


def validate(argv):
    if not argv:
        c.die("give the command to queue after --, for example: -- x.py post --text-file post.txt")
    script = os.path.basename(argv[0])
    if script not in WRITES:
        c.die("only these scripts can be queued: %s" % ", ".join(sorted(WRITES)))
    if len(argv) < 2 or argv[1] not in WRITES[script]:
        c.die("%s can queue: %s" % (script, ", ".join(WRITES[script])))
    if "--confirm" in argv:
        c.die("leave --confirm out. The queue adds it at publish time.")
    return [script] + argv[1:]


def cmd_add(args):
    argv = absolutize(validate(args.command))
    when = parse_time(args.at)
    result = run_script(argv, args.env_file, confirm=False)
    if result.returncode != 0:
        sys.stderr.write(result.stderr)
        c.die("the dry run failed, so nothing was queued.")
    try:
        plan = json.loads(result.stdout)
    except ValueError:
        plan = {"output": result.stdout.strip()}
    if not args.approve:
        c.out({"would_queue": argv, "at_utc": when.isoformat(), "plan": plan,
               "note": "Not queued. Show this to the account owner, then re-run with --approve."})
        return
    item = {"id": uuid.uuid4().hex[:8], "at": when.isoformat(), "argv": argv, "files": fingerprints(argv),
            "plan": plan, "approved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "status": "pending"}
    items = load()
    items.append(item)
    save(items)
    c.out({"queued": item["id"], "at_utc": item["at"], "command": argv})


def cmd_list(args):
    items = load()
    if not args.all:
        items = [i for i in items if i["status"] == "pending"]
    c.out([{"id": i["id"], "at_utc": i["at"], "status": i["status"], "command": " ".join(i["argv"][:2]),
            "files": [os.path.basename(f) for f in i["files"]]} for i in sorted(items, key=lambda i: i["at"])])


def cmd_remove(args):
    items = load()
    kept = [i for i in items if i["id"] != args.id]
    if len(kept) == len(items):
        c.die("no queued item %s." % args.id)
    save(kept)
    c.out({"removed": args.id})


def cmd_run_due(args):
    now = parse_time(args.now) if args.now else datetime.datetime.now(datetime.timezone.utc)
    items = load()
    report = []
    for item in items:
        if item["status"] != "pending" or parse_time(item["at"]) > now:
            continue
        changed = [f for f, digest in item["files"].items() if not os.path.isfile(f) or sha256(f) != digest]
        if changed:
            item.update({"status": "skipped", "result": "files changed or missing since approval: %s" % changed})
        else:
            result = run_script(item["argv"], args.env_file, confirm=True)
            item["ran_at"] = now.isoformat()
            if result.returncode == 0:
                item["status"] = "done"
                try:
                    item["result"] = json.loads(result.stdout)
                except ValueError:
                    item["result"] = result.stdout.strip()[-500:]
            else:
                item.update({"status": "failed", "result": result.stderr.strip()[-500:]})
        report.append({"id": item["id"], "status": item["status"], "result": item.get("result")})
        save(items)
    c.out({"ran": report, "checked_at_utc": now.isoformat()})


def cmd_cron(args):
    here = os.path.abspath(__file__)
    project = os.getcwd()
    print("Add this line with `crontab -e` to publish due posts every 15 minutes:\n")
    print("*/15 * * * * cd %s && %s %s run-due >> .henri-gram/queue.log 2>&1" % (project, sys.executable, here))
    print("\nThe computer has to be awake. For an always-on scheduler, see references/open-source-stack.md (Postiz).")


def main(argv=None):
    raw = list(sys.argv[1:] if argv is None else argv)
    command = []
    if "--" in raw:
        split = raw.index("--")
        raw, command = raw[:split], raw[split + 1:]
    parser = argparse.ArgumentParser(description="Approved-post queue for henri-gram.")
    c.add_env_arg(parser)
    sub = parser.add_subparsers(dest="action", required=True)
    add = sub.add_parser("add", help="queue a post: add --at TIME [--approve] -- script.py command args")
    add.add_argument("--at", required=True)
    add.add_argument("--approve", action="store_true", help="the owner approved this exact post")
    ls = sub.add_parser("list")
    ls.add_argument("--all", action="store_true", help="include done, failed and skipped")
    rm = sub.add_parser("remove")
    rm.add_argument("id")
    run = sub.add_parser("run-due")
    run.add_argument("--now", help=argparse.SUPPRESS)
    sub.add_parser("cron")
    args = parser.parse_args(raw)
    args.command = command
    c.load_env(args.env_file)
    args.env_file = os.path.abspath(args.env_file) if os.path.isfile(args.env_file) else args.env_file
    {"add": cmd_add, "list": cmd_list, "remove": cmd_remove, "run-due": cmd_run_due, "cron": cmd_cron}[args.action](args)


if __name__ == "__main__":
    main()
