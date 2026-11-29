---
name: henri-gram
description: Runs a free Instagram content operation from Claude Code, covering niche research, hooks, scripts, animated and edited reels, sound, carousels, publishing, trial reels, comment replies and weekly reporting. Use this whenever the user mentions Instagram, reels, trial reels, hooks, short-form video, carousels, captions, posting, comment replies, content calendars or growing an account, or types /henri-gram, even if they do not name the skill.
---

# henri-gram

One command surface for running an Instagram account from Claude Code. It chains free, open tools for the thinking and the rendering, and ships its own small script for the part that touches Instagram, so nothing here needs a paid connector.

The person using this is usually a founder or operator, not a video editor. They want finished reels and a short yes/no decision, not a lecture on tooling. Keep replies short and put the thing to approve at the end.

## How to use it

`/henri-gram <ability> [arguments]`

With no ability, show the table below and ask which one. If the request is plain language ("make me a reel about X", "post this as a trial"), pick the ability that fits and say which one you picked.

| Ability | What it does |
| --- | --- |
| `setup` | Checks and installs dependencies, walks through the Meta app and token |
| `scan` | Finds what is working in the niche right now, returns five angles |
| `hooks` | Breaks down the opening seconds of winning reels, writes ten new hooks |
| `script` | Writes a reel script under 30 seconds with beats and on-screen text |
| `animate` | Topic to faceless animated reel: voice, scenes, 3D, sound, captions |
| `edit` | Filmed clip to finished reel: cuts, captions, reframes |
| `sound` | Listens to a finished video, fills silent cuts, checks sync |
| `carousel` | Topic to carousel slides rendered as images |
| `post` | Caption and tags, then publishes a reel after approval |
| `trial` | Publishes a reel as a trial reel, or runs a hook test across several |
| `comments` | Pulls new comments, drafts replies, sends the approved ones |
| `funnel` | Keyword comment to resource. Public reply until DMs are approved |
| `report` | Reads the numbers, says what to repeat and what to drop |
| `daily` | Chains scan, hooks, script, render and caption, then stops for approval |

Read `references/abilities.md` for the steps of the ability you are running. Read only the section you need.

## Ground rules

These exist because the skill acts on a real brand account. A wrong post is public and a leaked token lets anyone post as the brand.

1. **Nothing goes out without a yes.** Publishing, replying and deleting each need the person's explicit approval for that one action. The bundled script enforces this: every write is a dry run unless `--confirm` is passed. Show the dry run first, wait, then run with `--confirm` only after they agree. A general "go ahead with everything" earlier in the session does not cover a specific post they have not seen.
2. **Tokens never enter the chat.** The script reads `IG_ACCESS_TOKEN` and `IG_USER_ID` from the environment or a local `.env`. If they are missing, tell the person which variables to set and where. Do not ask them to paste a token, and do not print one.
3. **Watch before you ship.** Every rendered reel gets a look at its frames and, when earshot is installed, a sound check before the person sees it. Report what you checked.
4. **Licensed sound only.** Use openly licensed audio that allows commercial use, and log the credit line for every file in `credits.md`. See `references/sound-and-licensing.md`.
5. **No borrowed faces or brands.** Do not clone another creator's video, voice or likeness, and do not fake a real brand's logo. Study what works, then make something new.
6. **Say what is missing.** Each ability names the tools it prefers. If one is not installed, say so in one line, use the fallback in `references/abilities.md`, and keep going. Do not silently skip a step.

## The Instagram script

`scripts/ig.py` talks to Meta's official Instagram API using only the Python standard library. It is the only part of this skill that touches the account.

```
python scripts/ig.py check                       # account, followers, token works
python scripts/ig.py limit                       # posts left in the 24 hour window
python scripts/ig.py recent --n 10               # recent posts with basic numbers
python scripts/ig.py insights --media <id>       # numbers for one post
python scripts/ig.py reel --video-url <https url> --caption-file caption.txt
python scripts/ig.py reel --video-url <https url> --caption-file caption.txt --trial manual
python scripts/ig.py comments --media <id>
python scripts/ig.py reply --comment <id> --text "..."
```

Add `--confirm` to `reel` and `reply` only after approval. Without it they print exactly what would be sent and change nothing.

Instagram fetches the video itself, so the file must sit at a public HTTPS URL first. Local paths will not work. Ask where the person hosts files if you do not know.

If the person already runs an Instagram MCP server, it is fine to use that for reads. Use `scripts/ig.py` for trial reels either way, because most servers do not support them.

## Trial reels

A trial reel is shown to people who do not follow the account first, so an idea can be tested without the existing audience seeing it. Read `references/trial-reels.md` before running `trial`. The short version:

- `--trial manual`: the person decides in the Instagram app whether to share it with followers.
- `--trial auto`: Instagram shares it with followers on its own if it performs well.

The strongest use is a hook test: render the same reel with three to five different openings, post each as a manual trial, compare after a few days, and keep the winner.

## Setup

Run `setup` the first time, or whenever a check fails. Steps are in `references/setup.md`. Setup never needs a token in chat: it ends by telling the person which two variables to put in `.env` and then running `ig.py check`.

## Output conventions

- Reels: 9:16, 1080x1920, MP4, under 90 seconds unless asked otherwise.
- Carousels: 1080x1350 PNG, one file per slide, numbered.
- Work lands in `henri-gram-output/<date>-<slug>/` with the script, the video, `caption.txt` and `credits.md` together, so one folder is one post.
- End every run with: what was made, where it is, what was checked, and the one decision you need from the person.
