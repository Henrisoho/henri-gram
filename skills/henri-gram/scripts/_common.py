"""Shared helpers for the henri-gram platform scripts.

Standard library only. Every platform script imports this module.

Safety model, shared by every platform:
  * Credentials come from the environment, a local .env, or the local token
    store written by auth.py. They are never printed.
  * Each platform talks only to its own allowlisted API hosts.
  * Every write is a dry run unless --confirm is passed.
"""

import base64
import json
import os
import stat
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

LOCAL_TEST_HOSTS = ("127.0.0.1", "localhost")
DEFAULT_TOKEN_FILE = os.path.join(".henri-gram", "tokens.json")

# OAuth providers. auth.py uses the authorize URLs; refresh uses the token URLs.
PROVIDERS = {
    "tiktok": {
        "authorize": "https://www.tiktok.com/v2/auth/authorize/",
        "token": "https://open.tiktokapis.com/v2/oauth/token/",
        "scopes": "user.info.basic,user.info.profile,user.info.stats,video.list,video.upload,video.publish",
        "scope_sep": ",",
        "client_id_env": "TIKTOK_CLIENT_KEY",
        "client_secret_env": "TIKTOK_CLIENT_SECRET",
        "pkce": "hex",
    },
    "x": {
        "authorize": "https://x.com/i/oauth2/authorize",
        "token": "https://api.x.com/2/oauth2/token",
        "scopes": "tweet.read tweet.write users.read media.write offline.access",
        "scope_sep": " ",
        "client_id_env": "X_CLIENT_ID",
        "client_secret_env": "X_CLIENT_SECRET",
        "pkce": "base64url",
    },
    "youtube": {
        "authorize": "https://accounts.google.com/o/oauth2/v2/auth",
        "token": "https://oauth2.googleapis.com/token",
        "scopes": " ".join([
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube.force-ssl",
            "https://www.googleapis.com/auth/yt-analytics.readonly",
        ]),
        "scope_sep": " ",
        "client_id_env": "YT_CLIENT_ID",
        "client_secret_env": "YT_CLIENT_SECRET",
        "pkce": "base64url",
    },
}

ENV_TOKEN = {"tiktok": "TIKTOK_ACCESS_TOKEN", "x": "X_ACCESS_TOKEN", "youtube": "YT_ACCESS_TOKEN"}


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
    if not path or not os.path.isfile(path):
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


def test_base():
    """Local mock base URL for the unit tests. Localhost only."""
    override = os.environ.get("HG_TEST_BASE_URL", "").strip()
    if not override:
        return ""
    if urllib.parse.urlparse(override).hostname not in LOCAL_TEST_HOSTS:
        die("HG_TEST_BASE_URL is for local tests and only accepts localhost.")
    return override.rstrip("/")


def host_allowed(url, allowed_suffixes):
    """True if url is https on an allowed host, or http(s) on localhost in test mode."""
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if test_base() and host in LOCAL_TEST_HOSTS:
        return True
    if parsed.scheme != "https":
        return False
    return any(host == s or host.endswith("." + s) for s in allowed_suffixes)


# ---------------------------------------------------------------- token store

def token_file():
    return os.environ.get("HG_TOKEN_FILE", "").strip() or DEFAULT_TOKEN_FILE


def read_store():
    path = token_file()
    if not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8") as handle:
        try:
            return json.load(handle)
        except ValueError:
            die("token store %s is not valid JSON. Delete it and run auth.py again." % path)


def write_store(store):
    path = token_file()
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(store, handle, indent=2)
    os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
    os.replace(tmp, path)


def save_token(platform, response):
    """Store an OAuth token response. Keeps an old refresh token if a refresh omits it."""
    store = read_store()
    old = store.get(platform, {})
    entry = {
        "access_token": response["access_token"],
        "refresh_token": response.get("refresh_token") or old.get("refresh_token"),
        "expires_at": int(time.time()) + int(response.get("expires_in") or 3600),
        "scope": response.get("scope") or old.get("scope"),
        "saved_at": int(time.time()),
    }
    if response.get("open_id"):
        entry["open_id"] = response["open_id"]
    if response.get("refresh_expires_in"):
        entry["refresh_expires_at"] = int(time.time()) + int(response["refresh_expires_in"])
    store[platform] = entry
    write_store(store)
    return entry


def token_url(platform):
    base = test_base()
    if base:
        return base + "/oauth/" + platform + "/token"
    return PROVIDERS[platform]["token"]


def post_form(url, fields, basic_auth=None):
    data = urllib.parse.urlencode(fields).encode("utf-8")
    headers = {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}
    if basic_auth:
        raw = ("%s:%s" % basic_auth).encode("utf-8")
        headers["Authorization"] = "Basic " + base64.b64encode(raw).decode("ascii")
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:300]
        raise ApiError("token endpoint HTTP %s: %s" % (exc.code, redact_all(body, fields)))
    except urllib.error.URLError as exc:
        raise ApiError("network error: %s" % exc.reason)


def redact_all(text, fields):
    for key in ("client_secret", "code", "code_verifier", "refresh_token"):
        value = fields.get(key)
        if value:
            text = text.replace(value, "[%s]" % key)
    return text


def refresh(platform):
    """Refresh a stored token. Returns the new access token."""
    store = read_store()
    entry = store.get(platform) or {}
    refresh_token = entry.get("refresh_token")
    if not refresh_token:
        die("%s token expired and there is no refresh token. Run: python auth.py %s" % (platform, platform))
    provider = PROVIDERS[platform]
    client_id = os.environ.get(provider["client_id_env"], "").strip()
    secret = os.environ.get(provider["client_secret_env"], "").strip()
    if not client_id:
        die("set %s in .env to refresh the %s token." % (provider["client_id_env"], platform))
    fields = {"grant_type": "refresh_token", "refresh_token": refresh_token}
    basic = None
    if platform == "tiktok":
        fields.update({"client_key": client_id, "client_secret": secret})
    elif platform == "x":
        fields["client_id"] = client_id
        basic = (client_id, secret) if secret else None
    else:
        fields.update({"client_id": client_id, "client_secret": secret})
    try:
        response = post_form(token_url(platform), fields, basic)
    except ApiError as exc:
        die("%s. Run: python auth.py %s" % (exc, platform))
    if "access_token" not in response:
        die("%s refresh did not return a token. Run: python auth.py %s" % (platform, platform))
    return save_token(platform, response)["access_token"]


def access_token(platform):
    """Return a live access token: env var first, then the token store, refreshing if needed."""
    env_value = os.environ.get(ENV_TOKEN[platform], "").strip()
    if env_value:
        return env_value
    entry = read_store().get(platform)
    if not entry:
        die(
            "%s is not connected. Run: python scripts/auth.py %s  (in your own terminal). "
            "Do not paste tokens into chat." % (platform, platform)
        )
    if int(entry.get("expires_at") or 0) - 60 <= time.time():
        log("%s token expired, refreshing" % platform)
        return refresh(platform)
    return entry["access_token"]


# ---------------------------------------------------------------- HTTP client

class Client:
    """JSON API client bound to one platform's allowlisted hosts."""

    def __init__(self, platform, base, allowed):
        self.platform = platform
        self.allowed = allowed
        self.token = access_token(platform)
        self.base = test_base() or base.rstrip("/")

    def redact(self, text):
        return text.replace(self.token, "[token]") if self.token else text

    def url(self, path, params=None, base=None):
        if path.startswith("http://") or path.startswith("https://"):
            url = path
        else:
            url = "%s/%s" % (base or self.base, path.lstrip("/"))
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        return url

    def request(self, method, url, data=None, headers=None, auth=True, timeout=120):
        if not host_allowed(url, self.allowed):
            raise ApiError("refusing to call %s: host is not on the %s allowlist" % (url.split("?")[0], self.platform))
        headers = dict(headers or {})
        if auth:
            headers["Authorization"] = "Bearer " + self.token
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            response = urllib.request.urlopen(request, timeout=timeout)
            return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as exc:
            # 308 is the normal "keep going" reply during a resumable upload.
            if exc.code == 308:
                return 308, dict(exc.headers), exc.read()
            raw = exc.read().decode("utf-8", "replace")
            raise ApiError(self.redact("HTTP %s: %s" % (exc.code, error_detail(raw))))
        except urllib.error.URLError as exc:
            raise ApiError(self.redact("network error: %s" % exc.reason))

    def json(self, method, path, params=None, body=None, base=None):
        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=UTF-8"
        _, _, raw = self.request(method, self.url(path, params, base), data, headers)
        text = raw.decode("utf-8") if raw else ""
        return json.loads(text) if text.strip() else {}


def error_detail(raw):
    try:
        data = json.loads(raw)
    except ValueError:
        return raw[:300]
    err = data.get("error")
    if isinstance(err, dict):
        parts = [str(err.get(k)) for k in ("message", "code", "error_subcode", "log_id") if err.get(k)]
        return " | ".join(parts) or raw[:300]
    if data.get("errors"):
        return "; ".join(str(e.get("message") or e.get("detail") or e) for e in data["errors"])[:300]
    if data.get("detail") or data.get("title"):
        return "%s %s" % (data.get("title", ""), data.get("detail", ""))
    return raw[:300]


# ---------------------------------------------------------------- helpers

def read_text(value, path, label):
    if value and path:
        die("use --%s or --%s-file, not both." % (label, label))
    if path:
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read().strip()
    return (value or "").strip()


def require_file(path, label="--video"):
    if not path or not os.path.isfile(path):
        die("%s file not found: %s" % (label, path))
    return os.path.getsize(path)


def dry_run(plan, note=None):
    plan["dry_run"] = True
    plan["note"] = note or "Nothing was sent. Show this to the account owner. Re-run with --confirm after they approve."
    out(plan)


def multipart_form(fields, files):
    """Build a multipart/form-data body. files: name -> (filename, bytes, content_type)."""
    boundary = "henrigram" + os.urandom(12).hex()
    lines = []
    for name, value in fields.items():
        lines.append(b"--" + boundary.encode())
        lines.append(('Content-Disposition: form-data; name="%s"' % name).encode())
        lines.append(b"")
        lines.append(str(value).encode("utf-8"))
    for name, (filename, blob, ctype) in files.items():
        lines.append(b"--" + boundary.encode())
        lines.append(('Content-Disposition: form-data; name="%s"; filename="%s"' % (name, filename)).encode())
        lines.append(("Content-Type: %s" % ctype).encode())
        lines.append(b"")
        lines.append(blob)
    lines.append(b"--" + boundary.encode() + b"--")
    lines.append(b"")
    return b"\r\n".join(lines), "multipart/form-data; boundary=" + boundary


def guess_type(path):
    ext = os.path.splitext(path)[1].lower()
    return {
        ".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".gif": "image/gif", ".webp": "image/webp",
        ".srt": "application/octet-stream", ".vtt": "text/vtt",
    }.get(ext, "application/octet-stream")


def add_env_arg(parser):
    parser.add_argument("--env-file", default=".env", help="path to a .env file (default: ./.env)")
