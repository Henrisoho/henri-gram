# Long-form YouTube

From a topic to an uploaded 8 to 20 minute video, faceless or with the person's own footage. Sections 1 to 4 are the `longform` ability (writing). Sections 5 to 9 are the `video` ability (making). Section 10 is publishing.

Work in one folder: `henri-gram-output/<date>-<slug>/`.

## 1. Pick the video

A long-form video needs a question people already search for or a story they would choose to sit through. Check three things before writing:

- **Demand:** the topic shows up in YouTube search suggestions, in `scan` results, or in the channel's own top videos.
- **Angle:** what this video says that the top five results on the topic do not.
- **Packaging first:** write the title and thumbnail idea (`package`) before the script. If it cannot be packaged, it will not be clicked, however good the script is.

Write the choice to `plan.md`: title, thumbnail idea, angle, target length, and the one thing a viewer should leave with.

## 2. Research

Collect facts with sources into `research.md`. Every number or claim in the script needs a source line. For deep topics, Hyperresearch (if installed) produces a cited report. Only start it if the person asks, and state its tier and budget first.

## 3. Outline for retention

| Part | Length | Job |
| --- | --- | --- |
| Cold open | 0:00 to 0:30 | Show the payoff or the stakes first. No "hey guys", no channel intro |
| Promise | 0:30 to 1:00 | Say exactly what the viewer gets by the end, and why it matters to them |
| Chapters | 3 to 7 of them | Each opens with its own mini hook and closes on a question that leads into the next |
| Pattern interrupts | every 60 to 90 s | A visual change, an example, a number, a story beat, a change of pace |
| Payoff | last 10 to 15% | Deliver the promise in full. Do not save it for a members video |
| End | 15 to 20 s | One next video to watch, no long goodbye |

Write `outline.md` with the chapter titles. These become the YouTube chapters.

## 4. Script

- Write for the ear: short sentences, one idea per sentence, read aloud at about 150 words a minute. Ten minutes is about 1,500 words.
- Mark chapters with `## Chapter title` lines and visual notes with `[B-ROLL: ...]`, `[CHART: ...]`, `[3D: ...]`, `[ON SCREEN: ...]` lines.
- Cut any sentence that repeats the previous one in other words.
- Write `script.md` (with markers) and `voiceover.txt` (only the spoken words, chapter by chapter, blank line between chapters).

Preferred: claude-youtube `script` (pattern interrupts and CTA placement) if installed. Fallback: this section.

## 5. Voice

- Default: HyperFrames TTS (Kokoro voices, local, no key). Narrate chapter by chapter so a bad take only redoes one chapter:
  `npx hyperframes tts chapter-01.txt --voice af_heart --output vo/01.wav`
- Kokoro handles short passages best. Split anything over a paragraph before narrating.
- The person's own voice: they record it, or clone it with Chatterbox (MIT, local) from their own sample, with their consent. Never clone anyone else.
- Join the chapters with FFmpeg, then `python scripts/transcribe.py vo/full.wav --out . --caption-words 12` for `words.json` and `captions.srt`.

## 6. Visuals

Build a shot list from the script markers, then make each shot:

| Marker | How |
| --- | --- |
| `[ON SCREEN]` text, titles, lower thirds | HyperFrames or Remotion compositions at 1920x1080 |
| `[CHART]` | HTML and a chart library rendered by HyperFrames, animated in |
| `[3D]` | Blender script rendered headless |
| `[B-ROLL]` | the person's footage first, then openly licensed images from Openverse or Wikimedia Commons (log every credit), or generated scenes |
| screen recordings | the person records them, or a headless browser capture for web pages they own |

Rules:
- Change the picture at least every 5 to 10 seconds. Static frames lose viewers.
- Time every cut to `words.json`.
- No other creators' footage, no stock with unclear license, no fake real-brand logos.

## 7. Assemble and render

1. One composition per chapter, timed to that chapter's voice file.
2. Render chapters separately, then join with FFmpeg concat. A broken chapter only re-renders itself.
3. Music bed at low level, ducked under speech. Effects through the `sound` ability.
4. Export `final.mp4`: H.264, AAC, 1920x1080 at 30 fps, or 3840x2160 if the source is that sharp.

## 8. Check

- Pull a frame every 30 seconds and look at all of them. Fix empty frames, overflowing text and anything off-brand.
- Run earshot on the full mix if installed. Listen for clipped audio and music louder than voice.
- Confirm `captions.srt` lines up at the start, middle and end.
- Watch the first 60 seconds in full. If it does not hold the person's attention, fix it before anything else.

## 9. Package

Run `package` and `thumbnail` if not done. Build `chapters.txt` from the chapter start times in `words.json`:

```
0:00 Cold open title
1:05 First chapter
4:30 Second chapter
```

YouTube needs the first at 0:00, at least three chapters, and ten seconds or more between them. `yt.py` checks this.

## 10. Publish

Run the `youtube` ability. Upload private first. The person watches it on YouTube, then picks unlisted, public, or a scheduled time. After it is live, run `clip` for Shorts and `thread` for X. A week later, `yt.py analytics` shows average view percentage: where it falls below about 40%, the outline or the cold open needs work next time.
