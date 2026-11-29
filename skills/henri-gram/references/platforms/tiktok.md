# TikTok

Script: `scripts/tiktok.py`. Official Content Posting API and Display API. Connect with `python scripts/auth.py tiktok`.

## Two ways to post

| Mode | Command | What happens | Needs |
| --- | --- | --- | --- |
| Inbox (default) | `tiktok.py upload --video final.mp4` | Video lands in the creator's TikTok inbox as a draft. They add the caption, sound and privacy in the app, then post | `video.upload` scope. Works on an unaudited app |
| Direct | `tiktok.py upload --video final.mp4 --mode direct --title-file caption.txt` | Publishes to the profile | `video.publish` scope. Until TikTok audits the app: privacy must be `SELF_ONLY`, the account must be private, and at most 5 users can post per 24 hours |

Default to inbox. It is the free path and keeps a human tap before anything goes public, which TikTok's own guidelines expect.

Passing TikTok's Direct Post audit lifts the limits. The audit asks for a demo of a posting screen that shows the creator's name, lets them pick privacy, and gets their consent. henri-gram's dry run plus the person's yes covers the consent, but the audit is the developer's job, and TikTok sets no turnaround time.

## Before a direct post

`tiktok.py upload --mode direct` calls `creator_info` first and stops if the requested privacy is not on offer. It also respects the creator's comment, duet and stitch settings. Run `tiktok.py creator` to see the maximum video length for that account.

## Labels

- `--ai-generated` marks AI-generated content. Use it for animated or synthetic videos.
- `--paid-partnership` for content paid for by a third party. `--promotes-own-brand` for the person's own business.

## Photo posts (carousels)

`tiktok.py photos --image-url <url> --image-url <url> ...` with up to 35 images. TikTok pulls images from public HTTPS URLs on a domain verified in the developer app, so local files need hosting first. Default mode is inbox.

## Reading numbers

- `tiktok.py check`: followers, likes, video count (needs `user.info.stats`).
- `tiktok.py recent --n 20`: views, likes, comments and shares per video (needs `video.list`).
- `tiktok.py stats --ids a,b`: numbers for specific videos.

## What the API cannot do

- Reply to comments. Do it in the app.
- Trial posts like Instagram's. There is no equivalent.
- Schedule. Use `postqueue.py`.

## Specs

9:16, 1080x1920, MP4 or MOV, H.264. Caption up to 2,200 characters. Length limit per `tiktok.py creator`.

## Setup

1. developers.tiktok.com: create an app.
2. Add **Login Kit** and **Content Posting API**.
3. Scopes: `user.info.basic`, `user.info.profile`, `user.info.stats`, `video.list`, `video.upload`, and `video.publish` if direct posting is wanted.
4. Login Kit, Desktop: add redirect URI `http://127.0.0.1:8765/callback`.
5. Put `TIKTOK_CLIENT_KEY` and `TIKTOK_CLIENT_SECRET` in `.env`.
6. The person runs `python scripts/auth.py tiktok` in their own terminal and approves in the browser.
7. `python scripts/tiktok.py check`.

Sandbox mode works for testing with up to a few added test accounts. Access tokens last about a day and refresh on their own. Refresh tokens last about a year.
