---
name: video-generate
description: Optional. Generate a short clip or a still for a video-ai video with the user's own Higgsfield credits, showing the price and waiting for their yes before every generation. Use only when the user asks for Higgsfield or wants to spend its credits. Needs their Higgsfield account and the official CLI, already installed and logged in.
---

# video-generate: a generated shot, with the price agreed first

This is optional. Everything else in video-ai works without it and costs no credits: see [the default path](../video-basic/references/no-credits.md). Use it for the few shots HTML can't make, such as a real-looking place, person or object.

## Rules

- **Never spend credits without the user's yes for that price.** Show them the output of `price`, wait, then run with the code it printed. A yes for one generation is not a yes for the next one, a retry or a second take.
- **Generate only through `scripts/generate.py`.** Don't call `higgsfield generate create` yourself, even if another Higgsfield skill says to run it without estimating the cost.
- **Don't install the CLI or log in.** If `higgsfield` is missing or the session has expired, tell the user and stop. It is the [official CLI](https://github.com/higgsfield-ai/cli).
- **Ask before uploading any file of theirs.** See the terms below.

## Flow

Copy `scripts/generate.py` into the video's folder, or call it with `--dir <video folder>`.

```bash
python3 generate.py price seedance_2_5 --prompt "slow push in on a harbour at dawn" --duration 5 --draft true
```

It prints the price, the balance and a code. Show the user what it will make and what it costs. After they say yes:

```bash
python3 generate.py run seedance_2_5 --prompt "slow push in on a harbour at dawn" --duration 5 --draft true --id harbour --yes <code>
```

- The settings are the CLI's own: `higgsfield model list` names the models and `higgsfield model get <model>` their settings. Every setting is `--name value`, switches too (`--draft true`).
- The code covers the price and every setting, and works once. If either changed, `run` shows the new price and stops: ask again.
- If the price or the balance can't be read, nothing is generated. Don't work around it.
- A video can take several minutes, longer than some agents let a command run. Run it in the background. If it was cut off or gave up waiting, `python3 generate.py fetch <job id>` collects the result and spends nothing.
- If it says a job may or may not have been sent, look at `higgsfield generate list` before running anything again.
- `python3 generate.py log` shows what this video has cost. A failed job is usually refunded; a finished clip you don't like is not.

## What comes back

The file goes to `clips/` and into `clips.json` with `"source": "generated"`, the tool, model, prompt and credits, ready for the `clip` overlay: see [Clips and B-roll](../../docs/CLIPS.md). Its licence is `unknown`, so the render stops until the user has decided they may use it. Then set `"licence": "own"`, or pass `--licence own` to `run` once they have said so. Leave `realistic` out unless the shot is plainly unreal, so the publish kit reminds them about YouTube's disclosure rule.

## Spend less

1. **Draw it if you can.** Titles, charts, captions and motion are free in `video-basic`. Pay only for what HTML can't make.
2. **Price the options first.** `price` spends nothing. Compare resolution, length and model before asking.
3. **Approve a still before a video.** A still costs far less. Pass an approved one on by its job id, for example `--start-image <job id>` on a model that takes it.
4. **Draft first, one at a time.** On models with a `draft` setting, such as `seedance_2_5`, draft until the shot is right, then finish that take.
5. **Keep what works.** Reuse the same reference images and prompt wording. If one moment is off, a second take and a cut between the two can beat a third.

Points 3 to 5 are common practice; we haven't measured them.

## Your own files

The script refuses a file path, because the CLI uploads any local file it is given, even to price a job. To use a photo or a rough sketch, ask the user, then:

```bash
higgsfield upload create photo.jpg     # sends the file to Higgsfield and prints its id
python3 generate.py price <model> --prompt "..." --image <id>
```

## Plans and terms

Checked 28 December 2026; read the current pages before relying on this. It is not legal advice.

- Credits come with a paid plan and [expire each billing cycle](https://higgsfield.ai/pricing.md). The free generations offered on the website do not apply to the CLI. Not every plan includes every model.
- Under the [terms](https://higgsfield.ai/terms-of-use-agreement): you must be 18 or older, and need the consent of anyone shown. **Uploads and results may be used to train Higgsfield's models.** Higgsfield doesn't claim ownership of results or restrict their commercial use; rights in what you upload are still yours to check.
- Training an avatar (`soul-id`) has no price the CLI can show, so this skill doesn't run it.
