# Setup

Run through this once per machine and once per Instagram account. Report progress as a checklist. Stop at the two points marked STOP.

Before installing anything from a third-party repository, read its README and any SKILL.md, and tell the person in two lines what it will install and run. These are community projects. The person decides.

## 1. Core requirements

Needed for publishing, trial reels, comments and reports:

- Python 3.10 or later
- An Instagram Business or Creator account
- A Meta developer app with an access token (step 4)

Check: `python --version`

## 2. Rendering tools

Needed for `animate`, `edit`, `sound` and `carousel`. All free.

| Tool | Check | Install |
| --- | --- | --- |
| Node.js 22+ | `node -v` | nodejs.org |
| FFmpeg | `ffmpeg -version` | package manager |
| HyperFrames | `npx hyperframes doctor` | `npx skills add heygen-com/hyperframes` |
| Blender (optional, 3D) | `blender --version` | blender.org |
| earshot (optional, sound check) | `earshot --help` | github.com/Leonxlnx/earshot |
| Whisper (for `edit`) | `whisper --help` | `pip install openai-whisper` or faster-whisper |

Test the voice path: `npx hyperframes tts "Test line." --voice af_heart --output test.wav`

## 3. Writing skills (optional, recommended)

The Ootto content skills are MIT licensed and improve research, hooks and scripts. henri-gram works without them.

```
/plugin marketplace add Ootto-AI/claude-content-skills
/plugin install claude-content-skills@ootto-content-skills
```

Those skills promote Ootto's paid connector for posting. Ignore those steps. Posting goes through `scripts/ig.py`.

## 4. Meta app and token

STOP. The person does this part themselves in a browser. Give them this checklist and wait.

1. Switch the Instagram account to Business or Creator in the app's settings.
2. Go to developers.facebook.com, create an app, and add the Instagram product.
3. Choose one login path:
   - Instagram Login: simplest. Token starts with `IG`. Host is `graph.instagram.com`.
   - Facebook Login: needs the Instagram account linked to a Facebook Page. Token starts with `EAA`. Host is `graph.facebook.com`.
4. Generate a token with permission to read the profile, publish content, manage comments and read insights.
5. Exchange it for a long-lived token. It lasts about 60 days.
6. Copy the numeric Instagram account ID.

Then they create `.env` in the project folder themselves:

```
IG_ACCESS_TOKEN=paste-token-here
IG_USER_ID=paste-id-here
```

Remind them that `.env` must stay out of git. Check `.gitignore` contains `.env` and add it if not.

Do not ask for the token in chat. Do not read `.env` aloud or print its contents.

## 5. Verify

```
python scripts/ig.py check
python scripts/ig.py limit
python scripts/ig.py recent --n 3
```

`check` picks the API host from the token prefix. If it picks wrong, set `IG_GRAPH_HOST` in `.env`.

## 6. Media hosting

STOP. Ask the person where finished videos should be uploaded. Instagram downloads the file from a public HTTPS URL, so local files cannot be published directly. Any bucket or media host with a direct file link works. Record the answer in the project's CLAUDE.md so later runs do not ask again.

## 7. Token expiry

Long-lived tokens expire after about 60 days. Note the creation date in CLAUDE.md and remind the person when it passes 45 days.

## Troubleshooting

- `check` fails with an authentication error: the token is expired, lacks a permission, or belongs to the other login path.
- `reel` container ends in `ERROR`: usually the video URL is not publicly reachable, or the file breaks Instagram's format rules. Re-export as H.264 MP4 with AAC audio, 9:16.
- Trial reel rejected: the account may not be eligible. Relay the API's message.
