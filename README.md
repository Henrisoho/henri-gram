# henri-gram

A free, open-source socials and growth manager for Claude Code. Covers Instagram, TikTok, X and YouTube, both Shorts and long-form.

`henri-gram` is an agent skill. One command surface handles research, hooks, scripts, faceless animated videos, full long-form YouTube videos, clips, thumbnails, threads, publishing, trial reels, scheduling, comment replies and a cross-platform growth report. Free, open tools do the creative work. Small standard-library scripts talk to each platform's official API, so there is no paid connector in the loop and your tokens stay on your machine.

Nothing is posted without your approval. Every write is a dry run until you say yes.

**Think of it as a free version of Ootto.** Ootto is a paid connector that lets Claude run an Instagram account. henri-gram does the same core jobs and adds TikTok, X and YouTube long-form, using free tools and official APIs. There is no subscription, and no third-party server holds your tokens.

## Feedback wanted

This is an early version, and nobody has run it against live accounts yet. If you try it, please tell me what broke, what was confusing and what you want it to do next.

- [Leave feedback in the pinned issue](https://github.com/Henrisoho/henri-gram/issues/1)
- Found a bug? [Open an issue](https://github.com/Henrisoho/henri-gram/issues/new)
- PRs are welcome

## Instagram dashboard

![henri-gram Instagram dashboard, with sample data](docs/dashboard.png)

A stats dashboard that runs on your own machine. It shows reach and views against the previous period, daily reach and new followers, and every post with its reach, saves, shares, engagement and reel watch time. It also shows which formats and posting times work best, hashtags compared with your average, your audience by country, city, age and gender, and a short list of next moves worked out from your own posts.

```
python skills/henri-gram/scripts/dashboard.py --demo        # try it with sample data
python skills/henri-gram/scripts/dashboard.py               # your account, at http://127.0.0.1:8787
python skills/henri-gram/scripts/dashboard.py --export stats.html
```

Your token stays in the local Python process, and the browser only gets numbers. `--export` writes one self-contained HTML file you can send to a client or teammate, with no token inside.

## What it can do

| | Command | Result |
| --- | --- | --- |
| Set up | `/henri-gram setup` | Walks through each platform's developer app and connects it |
| Plan | `/henri-gram scan <niche>` | Five angles that are working now, with evidence |
| | `/henri-gram calendar` | A week of posts across platforms, one idea feeding many formats |
| Write | `/henri-gram hooks <idea>` | Ten ranked hooks |
| | `/henri-gram script <idea>` | A short-form script under 30 seconds |
| | `/henri-gram longform <topic>` | A YouTube script built for retention, with chapters |
| | `/henri-gram thread <idea>` | An X thread |
| | `/henri-gram package <video>` | Titles, description, tags and a thumbnail brief |
| Make | `/henri-gram animate <topic>` | A faceless animated reel, TikTok or Short |
| | `/henri-gram video <script>` | A full long-form YouTube video: voice, visuals, music, captions |
| | `/henri-gram edit <clip>` | A filmed clip cut into a finished vertical video |
| | `/henri-gram clip <long video>` | Several Shorts, reels and TikToks from one long video |
| | `/henri-gram thumbnail <title>` | Three thumbnail variants |
| | `/henri-gram carousel <topic>` | Carousel slides for Instagram and TikTok |
| Publish | `/henri-gram post <video>` | One asset to any mix of Instagram, TikTok, YouTube Shorts and X |
| | `/henri-gram trial <video>` | An Instagram trial reel, or a hook test across several |
| | `/henri-gram youtube <folder>` | Long-form upload with chapters, captions, thumbnail and schedule |
| | `/henri-gram queue` | Approve now, publish later, on any platform |
| Grow | `/henri-gram comments` | Drafted replies across Instagram, YouTube and X, sent after you approve |
| | `/henri-gram dashboard` | The Instagram stats dashboard |
| | `/henri-gram report` | One report across all platforms: what to repeat, drop and test |
| | `/henri-gram repurpose <asset>` | One asset into every format that fits each platform |
| | `/henri-gram daily` | Content for each platform, ready to approve |

## Platforms

| Platform | Post | Read numbers | Reply to comments | Cost |
| --- | --- | --- | --- | --- |
| Instagram | Reels, trial reels, carousels, stories | Yes, plus a local dashboard | Yes | Free |
| TikTok | Videos and photo posts, to your inbox as drafts (default) or directly | Yes | No API, use the app | Free |
| X | Posts, threads, images, video | Yes | Yes | Pay-per-use API, about $0.015 a post. Spend cap built in |
| YouTube | Long-form and Shorts, with chapters, captions, thumbnails, scheduling | Yes, including retention | Yes | Free |

Each platform has its own limits, especially TikTok before app audit and YouTube on unverified projects. See [`references/platforms/`](skills/henri-gram/references/platforms).

## Install

```
npx skills add Henrisoho/henri-gram
```

Or by hand:

```
git clone https://github.com/Henrisoho/henri-gram.git
cp -r henri-gram/skills/henri-gram ~/.claude/skills/
```

Then, in Claude Code:

```
/henri-gram setup
```

## Requirements

Publishing, scheduling, comments and reports need only Python 3.10+ (standard library, nothing to pip install) and a developer app per platform:

- Instagram: Business or Creator account and a Meta app
- TikTok: a TikTok for Developers app with Login Kit and Content Posting API
- X: an X developer app with credits
- YouTube: a Google Cloud project with the YouTube Data API

Making videos adds free tools, all optional, each with a fallback:

- [HyperFrames](https://github.com/heygen-com/hyperframes), Node.js 22+ and FFmpeg for scenes, captions and voice
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) for word timings, captions and cut points
- [Blender](https://www.blender.org/) for 3D shots
- [earshot](https://github.com/Leonxlnx/earshot) for sound effects and sync checks

Optional engines that henri-gram can hand work to, like OpenShorts for clipping, Remotion, Chatterbox for your own voice, and self-hosted Postiz for always-on scheduling, are listed with licenses in [`references/open-source-stack.md`](skills/henri-gram/references/open-source-stack.md). The same file lists what was rejected and why.

## Credentials

Copy `.env.example` to `.env` and fill it in yourself.

- Instagram uses a long-lived token in `.env`.
- TikTok, X and YouTube use OAuth. Put the app's client ID and secret in `.env`, then run `python skills/henri-gram/scripts/auth.py tiktok` (or `x`, `youtube`) in your own terminal. It opens your browser, you approve, and the token is saved to `.henri-gram/tokens.json` with owner-only permissions. Tokens refresh on their own.
- `python skills/henri-gram/scripts/auth.py status` shows what is connected, never the tokens.

Keep `.env` and `.henri-gram/` out of git. The scripts never print tokens, only talk to each platform's own API hosts, and the skill tells the agent never to ask for a token in chat.

## The scripts on their own

Everything in `skills/henri-gram/scripts/` works without Claude.

```
python ig.py reel --video-url <url> --caption-file caption.txt --trial manual [--confirm]
python ig.py carousel --item-url <1> --item-url <2> --caption-file caption.txt [--confirm]
python ig.py account --days 30
python dashboard.py --demo
python tiktok.py upload --video final.mp4 [--mode direct --title-file caption.txt] [--confirm]
python x.py thread --file thread.md [--confirm]
python yt.py upload --video final.mp4 --title-file title.txt --description-file description.md \
    --chapters-file chapters.txt --captions captions.srt --thumbnail thumb.png [--confirm]
python postqueue.py add --at 2026-12-01T09:00 --approve -- x.py post --text-file post.txt
python postqueue.py run-due
python report.py --md
python transcribe.py narration.wav --out out/
python openverse_audio.py "soft whoosh" --category sound_effect
```

Run any script with `--help` for every option.

## Safety model

- Dry run by default. Every write changes nothing without `--confirm`.
- One approval per action. The skill shows you the exact post first. Queued posts are approved when queued, and skipped if their files change afterward.
- X spend is estimated before every post and capped by `X_MONTHLY_BUDGET_USD`.
- Official APIs only. No cookie uploaders, no scraping logged-in sessions, no follow, like or DM automation.
- Licensed sound and images only, with credits logged per post.
- No cloning of other creators' videos, voices or likenesses. AI labels where platforms ask for them.

## Limits

- No live account has been tested yet. The tests run against local mocks of each API.
- TikTok direct posting is private-only until TikTok audits your app. Inbox drafts work right away.
- X has no free API tier.
- YouTube may keep API uploads private until your Google project is verified. The script tells you when this happens.
- Instagram needs media at a public URL, except local reel uploads with a Facebook Login token. Audience details need 100+ followers.
- DMs are not sent on any platform.
- No tool makes a post go viral. This one makes it cheap to test many ideas and see which ones work.

## Tests

```
python -m unittest discover -s tests -v
```

The tests use local mocks. They use no network and no real tokens.

## Not affiliated

This project is not affiliated with or endorsed by Instagram, Meta, TikTok, ByteDance, X, YouTube, Google, Anthropic, Ootto, HeyGen or any tool it calls. Use of each API is subject to that platform's terms. You are responsible for what you publish.

## License

MIT. See [LICENSE](LICENSE).
