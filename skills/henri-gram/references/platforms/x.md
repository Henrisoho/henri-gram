# X

Script: `scripts/x.py`. Official X API v2 with OAuth 2.0. Connect with `python scripts/auth.py x`.

## Cost

X sells API access pay-per-use. There is no free tier for new developer accounts. Third-party reports in late 2026 put a post at about $0.015, and about $0.20 when the post contains a link. Reads are billed too. Check console.x.com for current rates and set them in `.env`:

```
X_COST_PER_POST=0.015
X_COST_PER_POST_WITH_URL=0.20
X_MONTHLY_BUDGET_USD=10
```

Every dry run shows the estimate, this month's estimated spend and what is left. A post that would pass `X_MONTHLY_BUDGET_USD` is refused. Spend is logged in `.henri-gram/x-spend.json`. These are estimates: X's console has the real bill.

Ways to spend less:
- Put links in a reply or the last post of a thread, not in every post.
- Run `report` and `mentions` weekly, not daily.
- Draft on any day, post in batches.

If the person does not want to pay, henri-gram still writes the post or thread and the media. They paste it into X themselves.

## Posting

- One post: `x.py post --text-file post.txt [--media file]`.
- Reply: `x.py post --text "..." --reply-to <post id>`.
- Thread: `x.py thread --file thread.md`, with posts split by lines of `---` and `![](path)` lines for media.
- Media: up to 4 images, or 1 video or GIF, per post. Uploads use the chunked v2 media endpoints.
- 280 characters, links counted as 23. Pass `--long` only for accounts with Premium.

## Writing for X

- The first line is the hook. It shows before "Show more" and must stand alone.
- One idea per post. Numbers, specifics and plain claims beat adjectives.
- Native video and images travel further than links.
- Reply to replies in the first hour (through `comments`, with approval).

## Reading numbers

- `x.py recent --n 20`: impressions, likes, replies, reposts, quotes, bookmarks.
- `x.py metrics --ids a,b`.
- `x.py mentions --n 20` for `comments`.

## What this skill will not do

Auto-follow, auto-like, auto-DM, or reply to people who did not engage first. X restricts accounts for this, and it is spam.

## Setup

1. console.x.com: create a project and an app, and add credits.
2. User authentication settings: OAuth 2.0, app type **Native App** (public client) or **Web App** (confidential client), permissions **Read and write**.
3. Callback URI: `http://127.0.0.1:8765/callback`.
4. Put `X_CLIENT_ID` in `.env`, plus `X_CLIENT_SECRET` for a Web App.
5. The person runs `python scripts/auth.py x` in their own terminal and approves in the browser.
6. `python scripts/x.py check`.

Access tokens last two hours and refresh on their own (the `offline.access` scope). If auth gives trouble, X's official CLI `xurl` can confirm the app settings are right.
