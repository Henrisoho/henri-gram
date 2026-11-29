---
name: henri-gram
description: Free, open-source socials and growth manager for Claude Code. Researches, writes, renders, schedules and publishes for Instagram, TikTok, X and YouTube (Shorts and long-form), replies to comments, and reports what to repeat. Use this whenever the user mentions Instagram, reels, trial reels, TikTok, X or Twitter posts and threads, YouTube videos or Shorts, thumbnails, hooks, scripts, captions, carousels, posting, scheduling, a content calendar, comment replies, analytics or growing an account, or types /henri-gram, even if they do not name the skill.
---

# henri-gram

One command surface for running social accounts from Claude Code. Free, open tools do the thinking and rendering. Small standard-library scripts talk to each platform's official API, so no paid connector holds the account.

The person using this is usually a founder or operator, not an editor. They want finished posts and a short yes/no decision. Keep replies short and put the thing to approve at the end.

## How to use it

`/henri-gram <ability> [arguments]`

With no ability, show the table and ask which one. For plain language ("turn this video into a week of posts"), pick the ability that fits and say which one you picked.

| Group | Ability | What it does |
| --- | --- | --- |
| Set up | `setup` | Dependencies, developer apps and connections, per platform |
| Plan | `scan` | What is working in the niche now, five angles with evidence |
| | `calendar` | A week or month of posts across platforms, one idea feeding many formats |
| Write | `hooks` | Ten ranked openings for one idea |
| | `script` | Short-form script under 30 seconds |
| | `longform` | YouTube long-form: research, outline, retention script, chapters |
| | `thread` | An X thread from an idea, a video or an article |
| | `package` | Titles, thumbnail brief, description and tags for a YouTube video |
| Make | `animate` | Faceless animated reel or Short: voice, scenes, 3D, sound, captions |
| | `video` | Full long-form YouTube video rendered from a `longform` script |
| | `edit` | Filmed clip to finished vertical video |
| | `clip` | Long video to several Shorts, reels and TikToks |
| | `sound` | Fill silent cuts, check sync, log licenses |
| | `carousel` | Slides for Instagram and TikTok photo posts |
| | `thumbnail` | Three YouTube thumbnail variants rendered at 1280x720 |
| Publish | `post` | One finished asset to any mix of Instagram, TikTok, YouTube Shorts and X |
| | `trial` | Instagram trial reel, or a hook test across several |
| | `youtube` | Upload a long-form video with chapters, captions, thumbnail and schedule |
| | `queue` | Schedule approved posts for later, on any platform |
| Grow | `comments` | Draft replies across Instagram, YouTube and X mentions, send approved ones |
| | `funnel` | Keyword comment to resource, public reply until DMs are approved |
| | `dashboard` | Instagram stats dashboard in the browser, on the person's own machine |
| | `report` | One report across all platforms: what to repeat, drop and test |
| | `repurpose` | One asset into every format that fits each platform |
| | `daily` | One post per platform ready to approve, from one command |

Read `references/abilities.md` for the steps of the ability you are running. Read only the section you need. Platform rules are in `references/platforms/`. The long-form pipeline is in `references/longform.md`. Optional open-source engines, and what was rejected, are in `references/open-source-stack.md`.

## Ground rules

These exist because the skill acts on real brand accounts. A wrong post is public and a leaked token lets anyone post as the brand.

1. **Nothing goes out without a yes.** Publishing, replying, scheduling and privacy changes each need the person's explicit approval for that one action. Every script write is a dry run unless `--confirm` is passed. Show the dry run, wait, then run with `--confirm` only after they agree. A general "go ahead" earlier does not cover a post they have not seen. A queued post is approved when it is added with `--approve`, and only after they saw its dry run.
2. **Tokens never enter the chat.** Credentials come from `.env` or from `.henri-gram/tokens.json`, which `scripts/auth.py` writes when the person runs it in their own terminal. Never ask for a token or password, never print one, never read those files aloud.
3. **Money is said out loud.** X charges per post. Every X dry run shows the estimated cost and the month's spend. Say the number before asking for a yes. Respect `X_MONTHLY_BUDGET_USD`.
4. **Watch before you ship.** Every rendered video gets a look at its frames and, when earshot is installed, a sound check. Thumbnails and slides get looked at at phone size. Report what you checked.
5. **Licensed sound and images only.** Openly licensed for commercial use, made by the tools, or supplied by the person. Log credits in `credits.md`. See `references/sound-and-licensing.md`.
6. **No borrowed faces, voices or brands.** Do not clone another creator's video, voice or likeness, and do not fake a real brand's logo. A voice clone is only ever of the person themself, with their consent. Disclose realistic synthetic media where the platform asks (`yt.py --synthetic`, `tiktok.py --ai-generated`).
7. **Official APIs only.** No cookie or browser-session uploaders, no scraping of logged-in accounts, no follow, like or DM automation. These break platform terms and get accounts restricted.
8. **Say what is missing.** Each ability names its preferred tools and a fallback. If one is missing, say so in one line, take the fallback, and keep going.

## The scripts

All in `scripts/`, standard library only, every write a dry run without `--confirm`.

| Script | Platform | Main commands |
| --- | --- | --- |
| `ig.py` | Instagram | `check`, `limit`, `recent`, `insights`, `account`, `audience`, `reel [--trial manual\|auto] [--video local.mp4]`, `carousel`, `story`, `comments`, `reply`, `refresh-token` |
| `dashboard.py` | Instagram | local stats dashboard: `--demo` for sample data, `--export file.html` for a shareable snapshot |
| `tiktok.py` | TikTok | `check`, `creator`, `upload [--mode inbox\|direct]`, `photos`, `status`, `recent`, `stats` |
| `x.py` | X | `check`, `post [--media] [--reply-to]`, `thread --file`, `recent`, `metrics`, `mentions` |
| `yt.py` | YouTube | `check`, `upload [--short] [--chapters-file] [--thumbnail] [--captions] [--publish-at]`, `thumbnail`, `captions`, `set-privacy`, `recent`, `analytics`, `comments`, `reply` |
| `auth.py` | TikTok, X, YouTube | `tiktok`, `x`, `youtube`, `status`, `refresh`, `forget` (the person runs this) |
| `postqueue.py` | all | `add --at TIME [--approve] -- <script> <command> ...`, `list`, `remove`, `run-due`, `cron` |
| `report.py` | all | one growth report, `--md` for a table |
| `transcribe.py` | any media | word timings, `captions.srt`, `captions.vtt`, cut points (needs faster-whisper) |
| `openverse_audio.py` | any | openly licensed sound search with credit lines |

Platform facts that change what you do:

- **Instagram** publishes reels, trial reels, carousels (2 to 10 slides) and stories. Media comes from a public HTTPS URL. A local reel file can be uploaded directly only with a Facebook Login token. Instagram Login tokens last 60 days: `ig.py refresh-token` renews one in `.env`. See `references/platforms/instagram.md`.
- **TikTok** defaults to `--mode inbox`: the video lands in the creator's TikTok inbox and they finish the post in the app. Direct posting from an unaudited app is private-only. TikTok has no API for comment replies.
- **X** costs money per post, more if the post has a link. When cost matters, put the link in a reply instead of the first post.
- **YouTube** uploads default to private. Check `privacy_actual` in the result: some API projects get locked to private until Google verifies them.

## Output conventions

- Vertical video: 9:16, 1080x1920, MP4 (H.264, AAC). Under 90 seconds for reels, under 3 minutes for Shorts, TikTok per `tiktok.py creator`.
- Long-form: 16:9, 1920x1080 or 3840x2160, MP4.
- Carousels: 1080x1350 PNG for Instagram, 1080x1920 for TikTok photo posts.
- Thumbnails: 1280x720, under 2 MB.
- One folder per piece of content: `henri-gram-output/<date>-<slug>/`, holding the script, renders, `caption-<platform>.txt`, `captions.srt`, `credits.md` and `plan.md` together.
- End every run with: what was made, where it is, what was checked, and the one decision you need from the person.
