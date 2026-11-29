# YouTube

Script: `scripts/yt.py`. Official YouTube Data API v3 and YouTube Analytics API. Connect with `python scripts/auth.py youtube`. Free.

## Upload

```
python scripts/yt.py upload --video final.mp4 --title-file title.txt --description-file description.md \
  --chapters-file chapters.txt --captions captions.srt --thumbnail thumbnail-a.png --tags "a, b, c"
```

- Resumable upload in 8 MB chunks, so large long-form files are fine.
- Default privacy is **private**. Options: `--privacy unlisted`, `--privacy public`, or schedule with `--privacy private --publish-at 2026-12-01T15:00:00Z`.
- Subscribers are not notified unless `--notify` is passed.
- `--short` marks a vertical video under 3 minutes as a Short by adding `#Shorts`.
- `--synthetic` sets YouTube's disclosure for realistic altered or synthetic content. Use it when a viewer could mistake generated people, places or events for real ones. Clearly animated or stylized videos usually do not need it.
- `--made-for-kids` only when the video is made for children. It turns off comments and personalized ads.
- `--playlist <id>` adds it to a playlist.

Thumbnail, captions and playlist run after the upload. If one fails, the video is still up and the result says which part failed.

## Private lock on unverified projects

In 2020 Google locked uploads from unverified API projects to private. Google's docs in late 2026 conflict on whether that still applies. `yt.py` prints `privacy_requested` and `privacy_actual`. If they differ:

1. The video is fine. The person can change it in YouTube Studio by hand.
2. To lift the lock for API changes, the project goes through Google's API audit (the YouTube API Services form) and OAuth app verification.

## Chapters

`--chapters-file` takes lines of `M:SS Title` or `H:MM:SS Title`. The first must be 0:00, there must be at least three, and each must be at least 10 seconds long. `yt.py` checks these rules before uploading and appends the chapters to the description.

## Custom thumbnails

1280x720, under 2 MB, PNG or JPG. The channel must be phone-verified for custom thumbnails. `yt.py thumbnail --video-id <id> --image <file>` changes one later.

## Quota

Each Google Cloud project gets a daily quota. An upload costs far more than a read. A default project handles a handful of uploads a day, which is plenty for one channel. Do not loop uploads.

## Reading numbers

- `yt.py recent --n 10`: views, likes and comments per upload, with privacy and duration.
- `yt.py analytics --days 28`: views, watch time, average view duration, average view percentage, likes, shares and subscribers gained, per video. Average view percentage is the retention number to watch.
- `yt.py comments --video-id <id>` and `yt.py reply --comment <id> --text "..."` for `comments`.

## Long-form vs Shorts

| | Long-form | Shorts |
| --- | --- | --- |
| Shape | 16:9, 8 to 20 minutes for most channels | 9:16, under 3 minutes, best under 60 seconds |
| What wins | title and thumbnail click, then retention | first second, loop, watch-through |
| Chapters | yes | no |
| Thumbnail | decisive | barely shown |

Long-form is where watch time and subscribers come from. Shorts bring new viewers to the channel. Use `clip` to feed Shorts from every long-form video.

## Setup

1. console.cloud.google.com: create a project.
2. Enable **YouTube Data API v3** and **YouTube Analytics API**.
3. OAuth consent screen: External. Add the person's Google account as a test user.
4. Credentials: create an OAuth client ID of type **Desktop app**.
5. Put `YT_CLIENT_ID` and `YT_CLIENT_SECRET` in `.env`.
6. The person runs `python scripts/auth.py youtube` in their own terminal and approves in the browser. Google warns that the app is unverified. That is expected for a personal app they made themselves.
7. `python scripts/yt.py check`.

While the consent screen is in **Testing**, refresh tokens expire after 7 days and `auth.py youtube` has to be run again. Setting the app to **In production** keeps tokens longer. For an app used only by its owner, Google shows the unverified warning but does not block it.
