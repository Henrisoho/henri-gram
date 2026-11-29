# Open-source stack

What henri-gram builds on, what it can hand work to, and what it deliberately avoids. Checked on GitHub on 2026-11-28: stars, license and last push date. These projects move quickly, so check a repo's README before installing it, and tell the person in two lines what it will install and run.

## Core (henri-gram's own)

The platform scripts in `scripts/` use only the Python standard library and each platform's official API. That keeps the token on the person's machine and the attack surface small. The small MCP servers and uploaders below were read for ideas. Two were adopted: the X spend cap (from IvanBBaev/x-mcp's credit budget) and resumable uploads with automatic token refresh (common to the better YouTube MCP servers).

## Rendering and audio

| Project | License | Stars | Role in henri-gram |
| --- | --- | --- | --- |
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | Apache-2.0 | 92k | Default for scenes, captions and TTS. Its voices are Kokoro voices |
| [remotion-dev/remotion](https://github.com/remotion-dev/remotion) + [remotion-dev/skills](https://github.com/remotion-dev/skills) | Remotion license | 76k | Alternative renderer in React, with official agent skills. Free for individuals and small teams; larger companies need a license |
| [Leonxlnx/earshot](https://github.com/Leonxlnx/earshot) | MIT | 6k | Sound effects in code and the sync check |
| Blender | GPL | | 3D shots, rendered headless |
| FFmpeg | LGPL/GPL | | Cutting, joining, reframing, encoding |

## Voice

| Project | License | Stars | Use |
| --- | --- | --- | --- |
| [hexgrad/kokoro](https://github.com/hexgrad/kokoro) / [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) | Apache-2.0 / MIT | 10k / 3k | Clean narration on CPU. Already inside HyperFrames TTS. Best on short passages, so narrate long-form chapter by chapter |
| [resemble-ai/chatterbox](https://github.com/resemble-ai/chatterbox) | MIT | 28k | The person's own cloned voice, from their own sample, with consent. Never anyone else's voice |
| [rany2/edge-tts](https://github.com/rany2/edge-tts) | LGPL | 13k | Avoid for brand work. It uses Microsoft's online service without an agreement |

## Transcripts and clipping

| Project | License | Stars | Use |
| --- | --- | --- | --- |
| [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT | 27k | Behind `scripts/transcribe.py`: word timings, captions, cut points. `pip install faster-whisper` |
| [m-bain/whisperX](https://github.com/m-bain/whisperX) | BSD-2 | 26k | Better alignment and speaker labels for podcasts and interviews |
| [mutonby/openshorts](https://github.com/mutonby/openshorts) | MIT | 10k | Optional engine for `clip`: finds moments, tracks faces, stacks two speakers, has an MCP endpoint. Self-hosted needs Docker and 8 GB+ RAM, plus a Gemini key or a local LLM. Use self-hosted, not its cloud, to stay free |
| [NaufalRizqullah/opensource-clipping](https://github.com/NaufalRizqullah/opensource-clipping) | MIT | 0.6k | Lighter clipping alternative with face tracking and karaoke captions |
| [yt-dlp/yt-dlp](https://github.com/yt-dlp/yt-dlp) | Unlicense | 211k | Transcripts and metadata of reference videos for `scan` and `hooks`. Never to download and repost someone else's video |

## Writing and strategy skills (optional, work alongside henri-gram)

| Project | License | Stars | Use |
| --- | --- | --- | --- |
| [AgriciDaniel/claude-youtube](https://github.com/AgriciDaniel/claude-youtube) | MIT | 0.9k | 14 YouTube sub-skills: audits, SEO, retention scripts, thumbnails, Shorts. Strong for `longform` and `package` |
| [sergebulaev/youtube-skills](https://github.com/sergebulaev/youtube-skills) and its x, tiktok and instagram siblings | MIT | 0.1k | Titles, hooks and copy that strip AI tells. Ignore its paid Publora publishing; post with henri-gram |
| [Ootto-AI/claude-content-skills](https://github.com/Ootto-AI/claude-content-skills) | MIT | | Trend, hook and script skills. Ignore its paid connector steps |

## Bigger generators (optional)

| Project | License | Stars | Use |
| --- | --- | --- | --- |
| [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) | MIT | 146k | Fast stock-footage short videos (needs a free Pexels or Pixabay key). Good for volume tests. Output looks generic, so henri-gram's `animate` remains the default for brand work |

## Scheduling

| Option | When |
| --- | --- |
| `scripts/postqueue.py` (built in) | Default. Approve now, publish when `run-due` runs from cron or a Claude Code scheduled task. The computer must be awake |
| YouTube `--publish-at` | Native scheduling for YouTube, no queue needed |
| [gitroomhq/postiz-app](https://github.com/gitroomhq/postiz-app) self-hosted (AGPL-3.0, 43k stars) + [postiz-agent](https://github.com/gitroomhq/postiz-agent) | An always-on scheduler with a calendar UI and agent CLI. Heavier: Docker, Postgres, Redis, Temporal. It still needs the person's own TikTok, X and YouTube developer apps. Use the self-hosted version; the hosted one is paid |

## Official tools worth knowing

| Tool | Use |
| --- | --- |
| [xdevplatform/xurl](https://github.com/xdevplatform/xurl) (MIT) | X's official CLI. Handy to debug X app settings and OAuth |
| [googleapis/google-api-python-client](https://github.com/googleapis/google-api-python-client) | Google's client. Not needed here: `yt.py` calls the same endpoints with the standard library |

## Rejected, and why

| Project or approach | Why not |
| --- | --- |
| Cookie or Selenium TikTok uploaders ([wkaisertexas/tiktok-uploader](https://github.com/wkaisertexas/tiktok-uploader) and similar) | Drive the logged-in web app. Against TikTok's terms, break when the site changes, and put the account at risk |
| Scraper toolkits for X ([nirholas/XActions](https://github.com/nirholas/XActions) and similar) | Avoid the paid API by automating the website. Same account risk |
| Browser-automation YouTube uploaders | Same account risk, and the official API is free |
| Hosted MCP connectors (Upload-Post, Publora, PostOnce, OpenShorts Cloud, Postiz Cloud) | Paid, and a third party holds the account tokens |
| Small MCP servers with no license or very little use | Ideas taken, code not used. henri-gram's scripts are small enough to read in one sitting |
| ShortGPT | Reported unmaintained since early 2025 |
| Voice cloning of anyone but the person | Impersonation |
