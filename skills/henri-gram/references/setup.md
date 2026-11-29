# Setup

Run through this once per machine, then once per platform the person wants. Report progress as a checklist. Stop at every point marked STOP.

Before installing anything from a third-party repository, read its README and any SKILL.md, and tell the person in two lines what it will install and run. These are community projects. The person decides.

## 1. Ask which platforms

Instagram, TikTok, X, YouTube, or a mix. Only set up what they will use. Say up front that X charges per post (see `platforms/x.md`), and the others are free.

## 2. Core requirements

- Python 3.10 or later: `python --version`
- `.gitignore` in the project contains `.env` and `.henri-gram/`. Add them if not.
- Copy `.env.example` to `.env`. The person fills it in themself.

## 3. Rendering tools

Needed for making videos, not for posting. All free.

| Tool | Check | Install |
| --- | --- | --- |
| Node.js 22+ | `node -v` | nodejs.org |
| FFmpeg | `ffmpeg -version` | package manager |
| HyperFrames | `npx hyperframes doctor` | `npx skills add heygen-com/hyperframes` |
| faster-whisper | `python -c "import faster_whisper"` | `pip install faster-whisper` |
| Blender (optional, 3D) | `blender --version` | blender.org |
| earshot (optional, sound check) | `earshot --help` | github.com/Leonxlnx/earshot |

Test the voice path: `npx hyperframes tts "Test line." --voice af_heart --output test.wav`, then `python scripts/transcribe.py test.wav --out /tmp/hg-test`.

Optional engines and writing skills are listed in `open-source-stack.md`. Offer them, do not install them unasked.

## 4. Instagram

STOP. The person does this in a browser.

1. Switch the Instagram account to Business or Creator.
2. developers.facebook.com: create an app, add the Instagram product.
3. Choose a login path. Instagram Login is simplest: token starts with `IG`, host `graph.instagram.com`. Facebook Login needs the account linked to a Facebook Page: token starts with `EAA`, host `graph.facebook.com`.
4. Generate a token with permission to read the profile, publish content, manage comments and read insights. Exchange it for a long-lived token (about 60 days).
5. Copy the numeric Instagram account ID.
6. Put `IG_ACCESS_TOKEN` and `IG_USER_ID` in `.env` themself.

Verify: `python scripts/ig.py check`, `ig.py limit`, `ig.py recent --n 3`.

Media hosting: Instagram downloads videos from a public HTTPS URL. STOP and ask where finished videos should be uploaded. Record the answer in the project's CLAUDE.md.

Token expiry: long-lived tokens last about 60 days. For an Instagram Login token (starts with `IG`), `python scripts/ig.py refresh-token --confirm` renews it in `.env` once it is at least a day old, and writes `IG_TOKEN_EXPIRES_AT`. Remind the person when that date is under 15 days away. For a Facebook Login token, note the creation date in CLAUDE.md and remind them at 45 days to make a new one.

Try the dashboard: `python scripts/dashboard.py` (or `--demo` before connecting).

## 5. TikTok

Follow the Setup section of `platforms/tiktok.md`. STOP while the person creates the app and runs `python scripts/auth.py tiktok`. Verify with `tiktok.py check`.

## 6. X

Follow the Setup section of `platforms/x.md`. Confirm the person accepts the per-post cost and agree on `X_MONTHLY_BUDGET_USD` before connecting. STOP while they create the app and run `python scripts/auth.py x`. Verify with `x.py check`.

## 7. YouTube

Follow the Setup section of `platforms/youtube.md`. STOP while the person creates the Google Cloud project and runs `python scripts/auth.py youtube`. Verify with `yt.py check`. Then do one private test upload of a short clip and check `privacy_actual`.

## 8. Confirm

`python scripts/auth.py status` lists every platform and whether it is connected, with no tokens shown. Then `python scripts/report.py --md` for a first baseline.

## Rules for every step

- Never ask for a token, password or client secret in chat. The person types them into `.env` or the browser.
- Never print or read aloud `.env` or `.henri-gram/tokens.json`.
- `auth.py` opens a browser and listens on `127.0.0.1:8765`. The person runs it in their own terminal, not through the agent. Change the port with `--port` or `HG_AUTH_PORT`, and register the same redirect URI in the developer app.

## Troubleshooting

- `check` fails with an authentication error: the token expired, lacks a permission, or belongs to another login path. For TikTok, X and YouTube, run `auth.py <platform>` again.
- Instagram `reel` container ends in `ERROR`: the video URL is not publicly reachable, or the file breaks format rules. Re-export as H.264 MP4 with AAC audio, 9:16.
- TikTok `unaudited_client_can_only_post_to_private_accounts`: use inbox mode, or set the account private and post `SELF_ONLY`.
- X HTTP 402 or credit errors: the X account is out of credits. The person adds credits in console.x.com.
- YouTube `quotaExceeded`: the project hit its daily quota. Wait until midnight Pacific time.
- YouTube upload stuck private: see "Private lock" in `platforms/youtube.md`.
