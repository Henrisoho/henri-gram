# Abilities

Each section is one ability. Read only the one you are running.

Contents: scan, hooks, script, animate, edit, sound, carousel, post, trial, comments, funnel, report, daily.

Every ability lists preferred tools and a fallback. The fallback is always "do it yourself with what is installed", so a missing tool lowers polish and never blocks the run. Say which path you took.

## scan

Goal: learn what is working in the niche in the last 30 days, so the next reel starts from evidence.

Inputs: a niche in a few words, or a brand website to infer it from.

Steps:
1. Pull the account's own recent numbers with `python scripts/ig.py recent --n 20`. The account's own winners are the best evidence available.
2. Search the open web, Reddit and YouTube for the niche's most watched short videos and most discussed questions. Use Agent Reach if installed, otherwise web search.
3. If the Ootto content skills are installed, run Trend Spotter and Competitor Teardown on what you found.
4. Group what repeats: opening moves, formats, visual styles, recurring questions.

Output: five angles. Each has one line on the idea, why it should work, and a link to the evidence. Mark any angle that rests on thin evidence.

Honest limit: Instagram and TikTok do not expose a niche's top posts for free. Do not present guesses about their rankings as data.

## hooks

Goal: ten openings for one idea, ranked.

Steps:
1. Take two or three reference reels the person supplies or that `scan` surfaced. If ootto-watch or another video reader is installed, read the frames and transcript of the first three seconds. Otherwise work from the transcript and description.
2. Note what happens on screen in the first second, what is said, and what question it plants.
3. Write ten new hooks for the person's idea. If the Ootto skills are installed, use Viral Hook Writer and the virality checklist.

A hook is what the viewer sees and hears in the first two to three seconds. Something has to happen on screen, not only in the words. Good hooks plant a specific question the rest of the reel answers. They do not promise what the reel cannot deliver.

Output: ten hooks, ranked, each with the spoken line, the on-screen text and the visual.

## script

Goal: a reel script that holds attention to the end.

Shape:
- Hook in the first two seconds.
- One idea only. Cut anything that is a second idea.
- A beat change every two to four seconds: a new visual, a cut, a number, a reveal.
- Payoff before 25 seconds. Total under 30 unless asked.
- A soft call to action in the last line. One ask.

Output: a table of beats with time, spoken line, on-screen text and visual. Then the full voiceover as plain text for the voice step.

Preferred: Reel Scripter and Reel Builder from the Ootto skills. Fallback: write it directly to the shape above.

## animate

Goal: a faceless animated reel from a topic, with no camera.

Steps:
1. Run `script` if there is no script yet.
2. Voice: `npx hyperframes tts voiceover.txt --voice af_heart --output narration.wav`. Then `npx hyperframes transcribe narration.wav` for word-level timing.
3. Scenes: build each beat as a HyperFrames composition at 1080x1920. Time scene changes to the word timings, not to guesses.
4. 3D shots, only where they add something: write a Blender Python script and render headless with `blender --background --python scene.py`. Bring the frames in as a clip.
5. Captions: word-timed, large, inside the safe area. Keep text clear of the bottom fifth and the right edge, where the app's buttons sit.
6. Sound: run the `sound` ability.
7. Render to MP4. Extract five frames across the video and look at them. Fix overflow, unreadable text and empty frames before reporting.

Fallbacks: no HyperFrames, use Remotion if present, otherwise HTML plus a headless browser capture and FFmpeg. No Blender, skip 3D and say so. No TTS, deliver a silent cut with captions and ask the person to record the line.

## edit

Goal: turn a filmed clip into a finished reel.

Steps:
1. Transcribe with word timestamps (Whisper or faster-whisper).
2. Cut silences and false starts on word boundaries. Keep the best take of each line.
3. Reframe to 9:16 with the speaker's eyes in the upper third.
4. Add word-timed captions and a text hook over the first two seconds.
5. Run `sound`, then check frames.

Preferred: a talking-head editing skill if one is installed. Fallback: Whisper plus FFmpeg directly.

## sound

Goal: every cut has a sound, and every sound lands on its cut.

Steps:
1. If earshot is installed, run `earshot timeline <audio> --video <video>` and read where cuts have no sound or sounds miss the cut.
2. For each gap, try earshot's own sound bank first. If nothing fits, search with `python scripts/openverse_audio.py "<what it should sound like>"`.
3. Mix effects well under the voice. A sound effect that competes with the narration is worse than none.
4. Re-run the timeline check.
5. Append every external file to `credits.md`.

Fallback without earshot: place effects from the cut list by hand and tell the person the mix was not checked by ear.

## carousel

Goal: a carousel that earns the swipe.

Steps:
1. Slide one is the hook. It has one job: make the second slide necessary.
2. One point per slide, five to nine slides, last slide is the ask.
3. Build slides as HTML at 1080x1350 and render each to PNG.
4. Look at every slide at phone size before reporting.

Publishing carousels through `ig.py` is not built yet. Hand the person the numbered PNGs and the caption.

## post

Goal: publish a finished reel the person has approved.

Steps:
1. Write `caption.txt`: first line carries the idea, then the body, then a small set of specific tags.
2. Confirm the video is at a public HTTPS URL. If not, ask where to upload it.
3. `python scripts/ig.py limit` to confirm there is room in the 24 hour window.
4. Run `python scripts/ig.py reel --video-url <url> --caption-file caption.txt` with no `--confirm`. Show the dry run.
5. Wait for a yes. Then run again with `--confirm`.
6. Report the permalink.

## trial

Read `references/trial-reels.md` first.

Single trial:
1. Same as `post`, with `--trial manual` or `--trial auto`.
2. Default to `manual` unless the person asks for auto. Manual keeps the decision with them.

Hook test:
1. Take one script and write three to five different hooks with `hooks`.
2. Render one reel per hook. Everything after the first three seconds stays identical, so the hook is the only variable.
3. Post each as a manual trial, spaced out, one approval per post.
4. After at least three days, run `report` on those posts.
5. Recommend one winner and tell the person to share it with followers from the Instagram app.

## comments

Goal: reply to real people quickly without sounding like a bot.

Steps:
1. `python scripts/ig.py recent --n 5`, then `python scripts/ig.py comments --media <id>` for each.
2. Skip spam and anything already answered.
3. Draft a reply per comment: short, specific to what they said, in the brand's voice. No reply is better than a generic one.
4. Show the drafts as a list. The person approves, edits or drops each.
5. Send approved ones with `python scripts/ig.py reply --comment <id> --text "..." --confirm`.

Never reply to complaints, legal threats, medical questions or press without flagging them to the person first.

## funnel

Goal: someone comments a keyword and receives a resource.

Sending a DM through the API needs Meta's messaging permission, which requires App Review. This skill does not send DMs.

Until that is approved:
1. Find comments containing the keyword.
2. Draft a public reply that thanks them and points to the link in bio.
3. Approve and send as in `comments`.

Tell the person plainly that the DM half is not active.

## report

Goal: decide what to make next from what happened.

Steps:
1. `python scripts/ig.py recent --n 20` and `insights --media <id>` for the last week's posts.
2. Rank by reach and by saves plus shares. Reach shows the hook worked. Saves and shares show the content did.
3. Name the top two and the bottom two, with one sentence each on the likely reason.
4. End with three decisions: one thing to repeat, one to drop, one to test.

Do not over-read small numbers. With fewer than ten posts, say the sample is too small to be sure.

## daily

Goal: one reel, ready for approval, from one command.

Chain: `scan` (reuse this week's scan if it exists) then pick the top unused angle, then `hooks`, `script`, `animate` or `edit`, `sound`, and write `caption.txt`.

Stop there. Never post from `daily`. End with the folder path, the chosen hook, what was checked, and the question: post normally, post as a trial, or revise.
