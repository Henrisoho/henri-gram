# Abilities

Each section is one ability. Read only the one you are running.

Contents: scan, calendar, hooks, script, longform, thread, package, animate, video, edit, clip, sound, carousel, thumbnail, post, trial, youtube, queue, comments, funnel, dashboard, report, repurpose, daily.

Every ability lists preferred tools and a fallback. The fallback is always "do it yourself with what is installed", so a missing tool lowers polish and never blocks the run. Say which path you took. Optional engines are described in `open-source-stack.md`.

## scan

Goal: learn what is working in the niche in the last 30 days, so the next post starts from evidence.

Inputs: a niche in a few words, or a brand website to infer it from.

Steps:
1. Pull the account's own numbers: `python scripts/report.py --n 20`. The account's own winners are the best evidence there is.
2. Search the open web, Reddit, YouTube and X for the niche's most watched short videos, most discussed questions and most shared threads. Use Agent Reach if installed, otherwise web search. For YouTube references, `yt-dlp --skip-download --write-auto-subs` gets a transcript to study. Never download someone else's video to repost it.
3. If writing skills are installed (Ootto content skills, claude-youtube), run their trend and competitor steps on what you found.
4. Group what repeats: opening moves, formats, lengths, visual styles, recurring questions. Note which platform each pattern came from. A TikTok pattern is not proof for YouTube long-form.

Output: five angles. Each has one line on the idea, the platform it fits best, why it should work, and a link to the evidence. Mark any angle that rests on thin evidence.

Honest limit: Instagram and TikTok do not expose a niche's top posts for free. Do not present guesses about their rankings as data.

## calendar

Goal: a posting plan the person can approve in one look.

Steps:
1. Ask for: platforms in use, posts per week they can sustain, and one or two content pillars. Default to what `report` shows they already post.
2. Build from hubs: one YouTube long-form or one strong idea per week is the hub. Each hub feeds Shorts, reels, TikToks, a carousel and an X thread (see `repurpose`).
3. Spread posts: no platform gets the same asset twice in a day. Leave one slot a week for a trial or hook test.
4. Write `henri-gram-output/calendar-<week>.md` as a table: date, platform, format, idea, hook, status.

Output: the calendar file and the three decisions it needs (topics to approve, which slot is the test, posting times).

## hooks

Goal: ten openings for one idea, ranked.

Steps:
1. Take two or three reference posts the person supplies or that `scan` surfaced. Read their first three seconds: frames and transcript for video, first line for X.
2. Note what happens on screen in the first second, what is said, and what question it plants.
3. Write ten new hooks. If the Ootto skills or claude-youtube `hook` are installed, use them and their checklists.

A hook is what the viewer sees and hears in the first two to three seconds. Something has to happen on screen, not only in the words. Good hooks plant a specific question the rest of the post answers, and never promise what it cannot deliver. On X the hook is the first line before "Show more".

Output: ten hooks, ranked, each with the spoken line, on-screen text and visual (or the first line for X).

## script

Goal: a short-form script that holds attention to the end.

Shape:
- Hook in the first two seconds.
- One idea only. Cut anything that is a second idea.
- A beat change every two to four seconds: a new visual, a cut, a number, a reveal.
- Payoff before 25 seconds. Total under 30 unless asked.
- One soft call to action in the last line.

Output: a beat table with time, spoken line, on-screen text and visual, then the full voiceover as plain text.

Works for reels, TikTok and Shorts alike. Note per-platform tweaks at the end (TikTok tolerates a faster open, Shorts loops well if the last line runs into the first).

## longform

Goal: a YouTube script built for retention, with chapters.

Follow `longform.md`, sections 1 to 4. Output: `outline.md`, `script.md` (with chapter markers and b-roll notes), `chapters.txt`, and `voiceover.txt`.

## thread

Goal: an X thread worth reading to the end.

Steps:
1. Source: an idea, a finished video's transcript (`transcribe.py`), an article, or a `longform` script.
2. First post: the hook, standalone, no link. It must make sense in a feed with no context.
3. Five to twelve posts. One point per post. Each post earns the next one.
4. Add an image, chart or short clip to one or two posts with a `![](path)` line.
5. Last post: the payoff and one ask. Put links in the last post or a reply, because a link raises the per-post price.
6. Write `thread.md` with posts split by lines of `---`.
7. Dry run: `python scripts/x.py thread --file thread.md`. Show the posts and the estimated cost. Post with `--confirm` after a yes.

## package

Goal: what makes someone click a YouTube video, and what keeps search finding it.

Steps:
1. Five title options under 60 characters, each paired with a thumbnail idea. A title and thumbnail should say different things that add up. They should not repeat each other.
2. Description: first two lines carry the promise (they show in search), then a short summary, chapters, links and credits.
3. Tags: a small set of specific phrases people search for. Tags matter little, so do not pad them.
4. Write `title.txt` (the pick), `titles.md` (all options), `description.md` and `tags.txt`.

Preferred: claude-youtube `seo` and `thumbnail`, or sergebulaev youtube-skills. Fallback: these steps.

## animate

Goal: a faceless animated vertical video from a topic, with no camera.

Steps:
1. Run `script` if there is no script yet.
2. Voice: `npx hyperframes tts voiceover.txt --voice af_heart --output narration.wav`. For a cleaner long read or the person's own cloned voice, see the TTS options in `open-source-stack.md`.
3. Timing: `python scripts/transcribe.py narration.wav --out <folder> --caption-words 4` for word timings and captions. Time scene changes to `words.json`, not to guesses.
4. Scenes: build each beat as a HyperFrames composition at 1080x1920. Remotion is the alternative if the person prefers React (check its license for companies).
5. 3D shots, only where they add something: a Blender Python script rendered headless with `blender --background --python scene.py`.
6. Captions: word-timed, large, inside the safe area. Keep text out of the bottom fifth and the right edge, where app buttons sit.
7. Sound: run `sound`.
8. Render to MP4. Extract five frames across the video and look at them. Fix overflow, unreadable text and empty frames before reporting.

Fallbacks: no HyperFrames, use Remotion, otherwise HTML plus a headless browser capture and FFmpeg. No Blender, skip 3D and say so. No TTS, deliver a silent cut with captions and ask the person to record the line.

## video

Goal: a finished long-form YouTube video from a `longform` script.

Follow `longform.md`, sections 5 to 9. Output: `final.mp4` (16:9), `captions.srt`, `thumbnail-a.png`, `thumbnail-b.png`, `thumbnail-c.png`, and the `package` files, all in one folder.

## edit

Goal: turn a filmed clip into a finished vertical video.

Steps:
1. `python scripts/transcribe.py clip.mp4 --out <folder>` for word timings and `gaps.json`.
2. Cut silences and false starts on word boundaries with FFmpeg. Keep the best take of each line.
3. Reframe to 9:16 with the speaker's eyes in the upper third.
4. Add word-timed captions and a text hook over the first two seconds.
5. Run `sound`, then check frames.

Preferred for heavy edits: OpenShorts or opensource-clipping (face tracking). Fallback: transcribe plus FFmpeg directly.

## clip

Goal: several short vertical videos from one long video.

Steps:
1. `python scripts/transcribe.py long.mp4 --out <folder> --caption-words 12`.
2. Read the transcript and pick three to eight moments of 20 to 60 seconds. Each must stand alone: it opens on a hook and ends on a payoff, with no "as I said earlier".
3. Cut each on word boundaries, reframe to 9:16, add captions and a text hook.
4. Check frames for each clip.
5. Write one caption per platform per clip.

Preferred: OpenShorts (MIT, self-hosted, face tracking and speaker stacking) when the person has Docker and 8 GB of RAM. Fallback: these steps with FFmpeg.

Only clip videos the person owns or has the rights to.

## sound

Goal: every cut has a sound, and every sound lands on its cut.

Steps:
1. If earshot is installed, run `earshot timeline <audio> --video <video>` and read where cuts have no sound or sounds miss the cut.
2. For each gap, try earshot's own sound bank first. If nothing fits, search with `python scripts/openverse_audio.py "<what it should sound like>"`.
3. Mix effects well under the voice. An effect that competes with the narration is worse than none. For long-form, add a music bed at a low level and duck it under speech.
4. Re-run the timeline check.
5. Append every external file to `credits.md`.

Fallback without earshot: place effects from the cut list by hand and tell the person the mix was not checked by ear.

## carousel

Goal: a carousel that earns the swipe.

Steps:
1. Slide one is the hook. Its only job is to make the second slide necessary.
2. One point per slide, five to nine slides, last slide is the ask.
3. Build slides as HTML and render each to PNG: 1080x1350 for Instagram, 1080x1920 for TikTok photo posts.
4. Look at every slide at phone size before reporting.

Publishing: upload the PNGs to the person's media host, then dry run `ig.py carousel --item-url <slide 1> --item-url <slide 2> ... --caption-file caption-instagram.txt` (2 to 10 slides, in order). TikTok photo posts go through `tiktok.py photos` (images on a domain verified in the TikTok app).

## thumbnail

Goal: three thumbnails worth testing.

Steps:
1. Start from the chosen title. The thumbnail shows the emotion or the result, and the title adds the context.
2. Three variants that differ in one big way: subject, text, or color.
3. Build each as HTML at 1280x720 and render to PNG under 2 MB. Three words of text or fewer, readable at 160 pixels wide.
4. Look at all three at small size side by side.
5. Use only the person's own photos, licensed images or rendered art. No other creators' faces.

Testing: YouTube Studio's Test and Compare runs a fair A/B test, and the person starts it in Studio. Without it, set one with `yt.py thumbnail`, wait a week, swap, and compare `yt.py analytics --metrics videoThumbnailImpressions,videoThumbnailImpressionsClickRate` across the two weeks. Say plainly that this is a rough comparison.

## post

Goal: publish one finished asset to every platform it fits, after one approval per platform.

Steps:
1. Ask which platforms, or default to the ones connected (`python scripts/auth.py status`).
2. Write a caption per platform in `caption-<platform>.txt`. Read the length rules in `platforms/`. Instagram and TikTok captions lead with the idea. X needs a standalone first line. Shorts need a title under 100 characters.
3. Dry run each:
   - Instagram: `python scripts/ig.py reel --video-url <https url> --caption-file caption-instagram.txt`
   - TikTok: `python scripts/tiktok.py upload --video final.mp4` (inbox), or `--mode direct --title-file caption-tiktok.txt` if the app is audited
   - YouTube Shorts: `python scripts/yt.py upload --video final.mp4 --title-file title.txt --short --privacy public`
   - X: `python scripts/x.py post --text-file caption-x.txt --media final.mp4`
4. Show all dry runs together, with the X cost. Ask for a yes per platform.
5. Run the approved ones with `--confirm`. Space them by a few minutes.
6. Report each link, and for TikTok inbox, tell the person to open TikTok to finish the post.

## trial

Read `platforms/instagram-trial-reels.md` first. Instagram only.

Single trial: same as `post` for Instagram, with `--trial manual` or `--trial auto`. Default to `manual`.

Hook test:
1. Take one script and write three to five different hooks with `hooks`.
2. Render one video per hook. Everything after the first three seconds stays identical, so the hook is the only variable.
3. Post each as a manual trial, spaced out, one approval per post.
4. After at least three days, run `report` on those posts.
5. Recommend one winner and tell the person to share it with followers from the Instagram app.

On TikTok there is no trial reel in the API. The closest is posting variants to a private test account, which tells you little. Say so if asked.

## youtube

Goal: upload a long-form video with everything attached.

Steps:
1. Confirm the folder has `final.mp4`, `title.txt`, `description.md`, `chapters.txt`, `captions.srt` and a chosen thumbnail.
2. Dry run:
   `python scripts/yt.py upload --video final.mp4 --title-file title.txt --description-file description.md --chapters-file chapters.txt --captions captions.srt --thumbnail thumbnail-a.png --tags "<tags>"`
3. Show it. Ask for privacy: private (default, check it on YouTube first), unlisted, public, or scheduled with `--privacy private --publish-at <ISO time>`.
4. Run with `--confirm`. Report the Studio link and `privacy_actual`. If YouTube locked it to private, explain why (see `platforms/youtube.md`) and that `yt.py set-privacy` changes it once the project is verified, or the person changes it in Studio.
5. Offer `clip` to make Shorts from it, and `thread` to promote it on X.

## queue

Goal: approve now, publish later.

Steps:
1. Build the exact command for the post, without `--confirm`.
2. Dry run it into the queue: `python scripts/postqueue.py add --at 2026-12-01T09:00 -- tiktok.py upload --video final.mp4`. Show the plan.
3. After a yes, add it for real: same command with `--approve`.
4. `python scripts/postqueue.py list` to show what is scheduled.
5. Publishing happens when `run-due` runs. Offer `python scripts/postqueue.py cron` for a crontab line, or a Claude Code scheduled task. The computer must be awake.

If a file changes after approval, the queue skips that post and says so. Times without a zone are local time.

## comments

Goal: reply to real people quickly without sounding like a bot.

Sources:
- Instagram: `ig.py recent --n 5`, then `ig.py comments --media <id>`
- YouTube: `yt.py recent --n 5`, then `yt.py comments --video-id <id>`
- X: `x.py mentions --n 20` (reads cost money on X, so do not poll)
- TikTok: no reply API. List the videos with new comments and tell the person to reply in the app.

Steps:
1. Skip spam and anything already answered.
2. Draft a reply per comment: short, specific to what they said, in the brand's voice. No reply is better than a generic one.
3. Show the drafts as one list across platforms. The person approves, edits or drops each.
4. Send the approved ones: `ig.py reply`, `yt.py reply`, `x.py post --reply-to <id>`, each with `--confirm`.

Never reply to complaints, legal threats, medical questions or press without flagging them to the person first.

## funnel

Goal: someone comments a keyword and receives a resource.

Sending a DM through any of these APIs needs extra permissions and review, and DM automation is where accounts get restricted. This skill does not send DMs.

Instead:
1. Find comments containing the keyword (Instagram, YouTube) or mentions containing it (X).
2. Draft a public reply that thanks them and points to the link in bio or the pinned comment.
3. Approve and send as in `comments`.

Tell the person plainly that the DM half is not active.

## dashboard

Goal: the person sees how their Instagram is doing, in a browser, without anything leaving their machine.

Steps:
1. Check the connection: `python scripts/ig.py check`. If it fails, run `setup` first. To show the layout before connecting, use `--demo`.
2. Start it in the background: `python scripts/dashboard.py`. It opens `http://127.0.0.1:8787`. Tell the person the address and that Ctrl+C stops it.
3. Walk them through what to look at first: the headline reach and its change, the Next moves card, then the posts table sorted by engagement.
4. For a client, a manager or a team: `python scripts/dashboard.py --export instagram-<date>.html --days 30` makes one file with the numbers and no token. Before they send it, tell them it includes post captions and audience breakdowns.

Answering in chat instead: `ig.py account --days 30` and `ig.py audience` return the same numbers as JSON. Lead with reach and its change, then the best and worst post, then one thing to do next.

Read `platforms/instagram.md` for what each number means and Instagram's limits.

## report

Goal: decide what to make next from what happened.

Steps:
1. `python scripts/report.py --n 20 --md` for every connected platform. For YouTube depth, add `yt.py analytics --days 28` (watch time and average view percentage).
2. Per platform, name the top two and bottom two posts with one sentence each on the likely reason.
3. Compare across platforms: the same idea doing well on one and badly on another usually means the format or hook was wrong for that platform, not the idea.
4. End with three decisions: one thing to repeat, one to drop, one to test.

What the numbers mean: reach or views show the hook worked. Saves, shares and, on YouTube, average view percentage show the content did. With fewer than ten posts on a platform, say the sample is too small to be sure.

X reads are billed, so run `report` for X weekly, not daily.

## repurpose

Goal: one asset becomes every format that fits.

From a long-form YouTube video:
- `clip` into three to eight Shorts, reels and TikToks
- `thread` from the transcript for X
- `carousel` from the main points, for Instagram and TikTok photo posts
- one community post or X post teasing the video, with the link in a reply

From a short video: cross-post it with `post`, write a thread on the idea, and test one new hook on it.

Each platform gets its own caption and cover. Never post the identical caption everywhere. Put the plan in the `calendar` file.

## daily

Goal: content ready to approve, from one command.

Chain: reuse this week's `scan` if it exists, otherwise run it. Take the top unused angle, then `hooks`, `script`, `animate` or `edit`, `sound`, and a caption per connected platform. Add an X post or short thread on the same idea.

Stop there. Never post from `daily`. End with the folder path, the chosen hook, what was checked, and the question: post now, queue for a time, post as a trial, or revise.
