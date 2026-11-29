# henri-gram

Run an Instagram account from Claude Code, for free.

`henri-gram` is an open-source agent skill. It turns one command into research, hooks, scripts, rendered reels, sound, publishing, trial reels, comment replies and a weekly report. It chains free tools for the creative work and ships its own small script for the part that touches Instagram, so there is no paid connector in the loop.

Nothing is posted without your approval. Every write is a dry run until you say yes.

**Think of it as a free version of Ootto.** Ootto is a paid connector that lets Claude run an Instagram account. henri-gram does the same core jobs (research, reels, posting, trial reels, comment replies, reporting) with free tools and Meta's official API. It has no subscription and no third-party server holding your token.

## Feedback wanted

This is v0.1, and nobody has run it against a live account yet. If you try it, please tell me what broke, what was confusing and what you want it to do next.

- [Leave feedback in the pinned issue](https://github.com/Henrisoho/henri-gram/issues)
- Found a bug? [Open an issue](https://github.com/Henrisoho/henri-gram/issues/new)
- PRs are welcome

## What it can do

| Command | Result |
| --- | --- |
| `/henri-gram setup` | Checks dependencies and walks you through the Meta app and token |
| `/henri-gram scan <niche>` | Five angles that are working in your niche right now, with evidence |
| `/henri-gram hooks <idea>` | Ten ranked hooks, built from how winning reels open |
| `/henri-gram script <idea>` | A reel script under 30 seconds with beats and on-screen text |
| `/henri-gram animate <topic>` | A faceless animated reel: voice, scenes, 3D, sound, captions |
| `/henri-gram edit <clip>` | A filmed clip cut into a finished reel |
| `/henri-gram sound <video>` | Silent cuts filled, sync checked |
| `/henri-gram carousel <topic>` | Carousel slides rendered as images |
| `/henri-gram post <video>` | Caption and tags, then a published reel after you approve |
| `/henri-gram trial <video>` | A trial reel, or a hook test across several trial reels |
| `/henri-gram comments` | Drafted replies to new comments, sent after you approve |
| `/henri-gram funnel <keyword>` | Keyword comment replies that point to your link in bio |
| `/henri-gram report` | What to repeat, what to drop, what to test |
| `/henri-gram daily` | One reel, ready to approve, from one command |

## Trial reels

A trial reel is shown to people who do not follow you first, so you can test an idea without your audience seeing it. Most Instagram tools for agents cannot post them. This one can.

```
python skills/henri-gram/scripts/ig.py reel \
  --video-url https://your-host/reel.mp4 \
  --caption-file caption.txt \
  --trial manual
```

- `--trial manual`: you decide in the Instagram app whether followers see it.
- `--trial auto`: Instagram shares it with followers if it performs well.

The command above is a dry run. Add `--confirm` to publish.

`/henri-gram trial` can also run a hook test: the same reel with three to five openings, each posted as a trial, then compared.

## Install

With the skills CLI:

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

Publishing, trial reels, comments and reports need only:

- Python 3.10 or later (standard library only, nothing to pip install)
- An Instagram Business or Creator account
- A free Meta developer app and a long-lived access token

Rendering adds free tools, all optional. Each ability falls back when one is missing:

- Node.js 22+, FFmpeg and [HyperFrames](https://github.com/heygen-com/hyperframes) for animated reels and voiceover
- [Blender](https://www.blender.org/) for 3D shots
- [earshot](https://github.com/Leonxlnx/earshot) for sound checks and generated effects
- Whisper for editing filmed clips
- [Ootto's free content skills](https://github.com/Ootto-AI/claude-content-skills) for stronger research, hooks and scripts

## Credentials

Create a `.env` file in your project folder. See `.env.example`.

```
IG_ACCESS_TOKEN=your-long-lived-token
IG_USER_ID=your-numeric-instagram-account-id
```

Keep `.env` out of git. The script never prints the token, only talks to `graph.facebook.com` or `graph.instagram.com`, and the skill tells the agent never to ask for a token in chat.

Long-lived tokens expire after about 60 days. Refresh before then.

## The script on its own

`skills/henri-gram/scripts/ig.py` works without Claude.

```
python ig.py check                         # token works, show the account
python ig.py limit                         # posts used in the 24 hour window
python ig.py recent --n 10                 # recent posts
python ig.py insights --media <id>         # numbers for one post
python ig.py reel --video-url <url> --caption-file caption.txt [--trial manual|auto] [--confirm]
python ig.py status --container <id>       # processing status
python ig.py publish --container <id> [--confirm]
python ig.py comments --media <id>
python ig.py reply --comment <id> --text "..." [--confirm]
```

Instagram downloads your video from a public HTTPS URL. Upload the file to any host with a direct link first.

`scripts/openverse_audio.py` searches [Openverse](https://openverse.org/) for openly licensed sound that allows commercial use and prints a credit line for each result.

## Safety model

- Dry run by default. `reel`, `publish` and `reply` change nothing without `--confirm`.
- One approval per action. The skill shows you the exact post or reply first.
- No DMs. Messaging needs Meta's App Review, so `funnel` replies in public only.
- Licensed sound only, with credits logged per post.
- No cloning of other creators' videos, voices or likenesses.

## Limits

- Carousels are rendered but not published by the script yet.
- Resumable upload of local files is not built. A public URL is required.
- Instagram does not expose a niche's top posts for free, so `scan` leans on your own numbers, Reddit, YouTube and the open web.
- Metric names for insights change between API versions. Pass `--metrics` if the default list is rejected.
- No tool makes a reel go viral. This one makes it cheap to test many ideas and see which ones work.

## Tests

```
python -m unittest discover -s tests -v
```

The tests run against a local mock. They use no network and no real token.

## Not affiliated

This project is not affiliated with or endorsed by Instagram, Meta, Anthropic, Ootto, HeyGen or any tool it calls. Use of the Instagram API is subject to Meta's platform terms. You are responsible for what you publish.

## License

MIT. See [LICENSE](LICENSE).
