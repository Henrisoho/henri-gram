# Trial reels

## What they are

A trial reel is shown to people who do not follow the account before any follower sees it. It lets an account test an idea, a format or a hook on a cold audience without the test landing in front of existing followers.

Instagram launched trial reels in the app in December 2024. Meta's Content Publishing API has accepted them since December 2025, for both login types.

## How to publish one

Publishing a trial reel is the normal reel flow with one extra field on the container:

```
trial_params = {"graduation_strategy": "MANUAL"}        # or "SS_PERFORMANCE"
```

The value is case-sensitive and must be one of those two.

`scripts/ig.py` handles this:

```
python scripts/ig.py reel --video-url https://.../reel.mp4 --caption-file caption.txt --trial manual
python scripts/ig.py reel --video-url https://.../reel.mp4 --caption-file caption.txt --trial auto
```

| Flag | API value | What happens next |
| --- | --- | --- |
| `--trial manual` | `MANUAL` | The person decides in the Instagram app whether to share it with followers |
| `--trial auto` | `SS_PERFORMANCE` | Instagram shares it with followers on its own if it performs well |

The script leaves `share_to_feed` out of a trial request, polls the container until it is `FINISHED`, publishes, then reads the post back so you can confirm it went out as a reel.

## Rules to know

- Professional accounts only. The API does not publish to personal accounts.
- Instagram sets a follower minimum for trial reels and has changed it over time. If the API rejects the request, relay the error message and suggest checking eligibility in the app.
- Trial reels count toward the account's API posting limit. Check `python scripts/ig.py limit` before a batch.
- "Graduating" a manual trial, meaning sharing it with followers, happens in the Instagram app. This skill does not do it.
- A trial reel is still public content. The approval rule applies exactly as it does to a normal post.

## Using trials well

The point of a trial is to learn one thing. Change one variable at a time.

Hook test (the default use):
1. One script, three to five different openings.
2. Identical from second three onward.
3. Post each as `manual`, at least a few hours apart.
4. Wait at least three days before comparing.
5. Compare reach first, then average watch time or completion if available, then saves and shares.
6. Share the winner with followers from the app. Leave the rest as trials.

Other good tests: two lengths of the same reel, voiceover against text only, two cover frames.

What a trial cannot tell you: how existing followers will react. A reel can win cold and still be off-brand for the audience that already knows the account. The person makes that call.

## When to choose auto

`auto` suits an account that posts often and trusts its quality bar, because Instagram decides without anyone checking. `manual` suits a brand account where someone should look before followers see it. When unsure, use `manual`.
