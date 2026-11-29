#!/usr/bin/env python3
"""Word-timed transcripts, captions and cut points from any audio or video file.

Uses faster-whisper (MIT) when installed:  pip install faster-whisper
Runs locally on CPU. The first run downloads the model.

  python transcribe.py narration.wav --out henri-gram-output/2026-12-01-topic/
  python transcribe.py clip.mp4 --model small --caption-words 4      # short lines for reels
  python transcribe.py long.mp4 --caption-words 12                    # sentence lines for YouTube

Writes, into --out:
  words.json    every word with start and end seconds (for scene timing and clipping)
  captions.srt  caption file (upload to YouTube, or burn in)
  captions.vtt  the same in WebVTT
  gaps.json     silences longer than --gap seconds (candidate cut points)
"""

import argparse
import json
import os
import sys


def stamp(seconds, sep=","):
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d%s%03d" % (h, m, s, sep, ms)


def caption_lines(words, max_words=6, max_seconds=4.0):
    """Group words into caption lines, breaking on punctuation, length or time."""
    lines, current = [], []
    for w in words:
        current.append(w)
        text = w["word"].strip()
        long_enough = len(current) >= max_words or (current[-1]["end"] - current[0]["start"]) >= max_seconds
        if long_enough or text.endswith((".", "?", "!")):
            lines.append(current)
            current = []
    if current:
        lines.append(current)
    return [{"start": l[0]["start"], "end": l[-1]["end"], "text": " ".join(w["word"].strip() for w in l)}
            for l in lines]


def to_srt(lines):
    blocks = []
    for i, l in enumerate(lines, 1):
        blocks.append("%d\n%s --> %s\n%s\n" % (i, stamp(l["start"]), stamp(l["end"]), l["text"]))
    return "\n".join(blocks)


def to_vtt(lines):
    body = "\n".join("%s --> %s\n%s\n" % (stamp(l["start"], "."), stamp(l["end"], "."), l["text"]) for l in lines)
    return "WEBVTT\n\n" + body


def gaps(words, minimum):
    found = []
    for a, b in zip(words, words[1:]):
        if b["start"] - a["end"] >= minimum:
            found.append({"after_word": a["word"].strip(), "start": round(a["end"], 2), "end": round(b["start"], 2),
                          "seconds": round(b["start"] - a["end"], 2)})
    return found


def transcribe(path, model_name, language):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("error: faster-whisper is not installed. Run: pip install faster-whisper")
    model = WhisperModel(model_name, device="auto", compute_type="int8")
    segments, info = model.transcribe(path, word_timestamps=True, language=language, vad_filter=True)
    words = []
    for seg in segments:
        for w in seg.words or []:
            words.append({"word": w.word, "start": round(w.start, 3), "end": round(w.end, 3),
                          "p": round(w.probability, 3)})
    return words, info.language


def main(argv=None):
    parser = argparse.ArgumentParser(description="Word-timed transcript, captions and cut points.")
    parser.add_argument("media")
    parser.add_argument("--out", default=".")
    parser.add_argument("--model", default="small", help="tiny, base, small, medium, large-v3")
    parser.add_argument("--language", help="force a language code, e.g. en")
    parser.add_argument("--caption-words", type=int, default=6)
    parser.add_argument("--gap", type=float, default=0.6, help="silence length that counts as a cut point")
    args = parser.parse_args(argv)
    if not os.path.isfile(args.media):
        sys.exit("error: file not found: %s" % args.media)
    os.makedirs(args.out, exist_ok=True)
    words, language = transcribe(args.media, args.model, args.language)
    lines = caption_lines(words, args.caption_words)
    files = {
        "words.json": json.dumps({"language": language, "words": words}, indent=1),
        "captions.srt": to_srt(lines),
        "captions.vtt": to_vtt(lines),
        "gaps.json": json.dumps(gaps(words, args.gap), indent=1),
    }
    for name, text in files.items():
        with open(os.path.join(args.out, name), "w", encoding="utf-8") as handle:
            handle.write(text)
    duration = words[-1]["end"] if words else 0
    print(json.dumps({"language": language, "words": len(words), "seconds": round(duration, 1),
                      "caption_lines": len(lines), "out": os.path.abspath(args.out),
                      "files": sorted(files)}, indent=2))


if __name__ == "__main__":
    main()
