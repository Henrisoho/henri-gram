# Instagram

Script: `scripts/ig.py`. Dashboard: `scripts/dashboard.py`. Official Instagram API (Graph API). Free. Setup is in `../setup.md`, section 4.

## Two login paths

| | Instagram Login | Facebook Login |
| --- | --- | --- |
| Token starts with | `IG` | `EAA` |
| Host | `graph.instagram.com` | `graph.facebook.com` |
| Needs a Facebook Page | No | Yes, linked to the Instagram account |
| Upload a local video file | No, use a public URL | Yes, `ig.py reel --video file.mp4` |
| Renew the token | `ig.py refresh-token --confirm` | New token from the Meta developer app |

`ig.py check` prints which login the token uses.

## Publishing

| What | Command | Notes |
| --- | --- | --- |
| Reel | `ig.py reel --video-url <https> --caption-file caption.txt` | 9:16 MP4 (H.264, AAC). `--cover-url` or `--thumb-offset` for the cover |
| Reel from a local file | `ig.py reel --video final.mp4 --caption-file caption.txt` | Facebook Login only. Resumable upload to `rupload.facebook.com` |
| Trial reel | add `--trial manual` or `--trial auto` | See `instagram-trial-reels.md` |
| Carousel | `ig.py carousel --item-url <1> --item-url <2> ... --caption-file caption.txt` | 2 to 10 slides, images or videos, in order. 1080x1350 works best |
| Story | `ig.py story --image-url <https>` or `--video-url <https>` | No caption. Links and stickers are added in the app |

Every write is a dry run until `--confirm`. All of them count against the account's 24 hour publishing limit: check with `ig.py limit`.

## Reading numbers

| Command | What it returns |
| --- | --- |
| `ig.py account --days 30` | Account totals (reach, views, accounts engaged, interactions, likes, comments, shares, saves, profile link taps, follows and unfollows), daily reach, daily new followers |
| `ig.py audience` | Followers by country, city, age and gender, plus followers online by hour |
| `ig.py recent --n 20` | Latest posts |
| `ig.py insights --media <id>` | Numbers for one post |
| `dashboard.py` | All of the above, in a browser |

What Instagram limits:
- Account numbers can be read for at most 30 days per request. `ig.py` splits longer ranges and adds them up. Meta keeps user metrics for about 90 days.
- Daily new-follower counts cover only the last 30 days.
- Audience details need 100 or more followers.
- Some metrics are missing for posts made before the account became a professional account. The dashboard notes this rather than failing.
- Metric names change between API versions. `impressions` was replaced by `views` in 2025. When a combined request fails, `ig.py` retries metric by metric and lists what was unavailable.
- About 200 API calls an hour per account. The dashboard caches results for 15 minutes. A full load costs roughly one call per post plus about 20.

## The dashboard

```
python scripts/dashboard.py                 # live, opens http://127.0.0.1:8787
python scripts/dashboard.py --demo          # sample data, no account needed
python scripts/dashboard.py --export stats.html --days 30
```

It shows:
- Accounts reached as the headline, with views, accounts engaged, interactions, engagement per reach, net new followers and profile link taps, each compared with the previous period
- Daily reach and daily new followers
- Next moves: what to repeat, make more of, drop and test, worked out from the posts in range
- Average reach by format, and when posts reach most (day and time of day)
- Every post with reach, views, likes, comments, shares, saves, engagement and reel watch time, sortable and filterable by format
- Hashtags used on two or more posts, compared with the account's average
- Followers online by hour, top countries and cities, age and gender

Ranges: 7, 30 or 90 days. Every chart has a table view. Light and dark follow the system setting.

How it stays safe:
- The server listens on 127.0.0.1 only, and rejects requests for any other host name, so other sites cannot read it.
- The token stays in the Python process. The browser only receives numbers.
- An exported snapshot is one HTML file with the numbers and post links. It has no token and makes no requests. Post thumbnails in it stop loading after a while, because Instagram rotates image links.

When the person asks how the account is doing, offer the dashboard, or read `ig.py account` and `ig.py audience` and answer in chat. Run it for them only in the background, and tell them the address.
