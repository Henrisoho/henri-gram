# Sound and licensing

A reel with someone else's music or sound can be muted, removed or claimed. Every sound in a henri-gram reel should be one of three things: made by the tools, openly licensed for commercial use, or supplied by the person.

## Sources, in order

1. **earshot's sound bank and synthesis.** Sounds are generated in code on the machine. Nothing to credit.
2. **Openverse.** A free search across openly licensed audio. No key needed.
3. **Files the person provides.** Ask where they came from if it is not obvious.

Do not pull audio from other creators' videos, from music streaming services or from "royalty free" compilations with no stated license.

## Searching Openverse

```
python scripts/openverse_audio.py "short whoosh transition"
python scripts/openverse_audio.py "soft ui click" --category sound_effect --max-seconds 3
python scripts/openverse_audio.py "ambient pad" --category music --json
```

The script asks only for results that allow commercial use. Each result prints its license and a ready credit line.

## Reading a license

| License | Use it in a brand reel? | Requirement |
| --- | --- | --- |
| CC0, Public Domain Mark | Yes | None. Credit is still good practice |
| CC BY | Yes | Credit the creator |
| CC BY-SA | Yes, with care | Credit, and share-alike terms apply to adaptations |
| Any license with NC | No | Non-commercial only |
| Any license with ND | Avoid | No edits allowed, and mixing is an edit |

When a file's license is unclear, skip it. There is always another whoosh.

## credits.md

Every post folder gets a `credits.md`. One line per external file:

```
- "Whoosh 03" by ExampleUser, CC BY 4.0, https://example.org/sound/123
```

If any file needs credit, add a short credits line to the caption as well and tell the person it is there.

## Voice

HyperFrames TTS runs local preset voices and needs no credit. Do not imitate a real person's voice. If the person wants their own voice, they record it or use a service they have an account with.
