---
title: The video-ai command
sidebar_label: CLI
description: An optional command that lists and runs every video-ai script, and checks your machine with doctor before you render.
---

# The `video-ai` command

`video-ai` is one command that lists and runs every script in the skills, and checks your machine before you render. It only forwards to the scripts in [`skills/`](https://github.com/rtorcato/video-ai/tree/main/skills), with their own arguments. It doesn't replace any of them.

:::note The CLI is optional
Every skill works without it. Each `SKILL.md` runs from a copied folder with no CLI installed, and nothing in a skill depends on it. Install it only if you want the single entry point and `doctor`.
:::

There are two ways to make a video, and the command works for both: [with only the AI plan you already have](guides/no-credits.md), where nothing costs video credits, or with extra shots from [your Higgsfield credits](skills/video-generate.md), where `video-ai generate` shows the price first.

## Install

With [uv](https://docs.astral.sh/uv/) or [pipx](https://pipx.pypa.io/):

```bash
uv tool install git+https://github.com/rtorcato/video-ai
# or
pipx install git+https://github.com/rtorcato/video-ai
```

From a checkout, `uv tool install .` does the same. It needs Python 3.10 or newer, and it installs Playwright as a dependency. The scripts ship inside the installed package, so `video-ai` finds them without the repo.

This installs the command, not everything the skills need. For ffmpeg, a browser and DaVinci Resolve, see [Install](./install.md#what-the-skills-need), then run `video-ai doctor`.

## Find a command

```bash
video-ai --help
```

`--help` (also `-h`, `help`, or no arguments) prints every subcommand, grouped by skill. To see a subcommand's own options, run it with `--help`; the script prints them.

An unknown command prints the help and exits with status 2.

## Command map

Each subcommand passes everything after its name, untouched, to one script under `skills/<skill>/scripts/`.

| Command | Skill | Script | What it does |
|---|---|---|---|
| `video-ai render` | `video-basic` | `render.py` | Film a page: stills, video, sheet, check, validate, kit, subs, clips, review, compose, grade |
| `video-ai validate` | `video-basic` | `beats.py` | Check `beats.json` files; changes nothing |
| `video-ai clips` | `video-basic` | `clips.py` | Check `clips.json` and cut its clips (`check` or `trim`); see the [clips guide](guides/clips.md) |
| `video-ai subs` | `video-basic` | `subs.py` | SRT and WebVTT from the beats' `vo` lines |
| `video-ai review` | `video-basic` | `review.py` | Write the local [review page](./review-page.md) |
| `video-ai compose` | `video-basic` | `compose.py` | Put a recorded take into the page's camera box |
| `video-ai overlay-rms` | `video-basic` | `overlay_rms.py` | Voice level per frame for the overlay styles' waveform |
| `video-ai grade` | `video-basic` | `grade.py` | Colour-grade a finished video (`apply` or `check`); see [Colour grading](./colour-grading.md) |
| `video-ai pro render` | `video-pro` | `render.py` | Render the layers for the Resolve timeline |
| `video-ai pro fcpxml` | `video-pro` | `make_fcpxml.py` | Write the FCPXML timeline |
| `video-ai voice` | `video-voice` | `voice.py` | `narrate`, `retime` or `mix` |
| `video-ai capture` | `video-capture` | `capture.py` | Film a web UI or real terminal output (`web` or `term`) |
| `video-ai generate` | `video-generate` | `generate.py` | Optional: price and run a Higgsfield generation (`price`, `run`, `fetch`, `log`) |
| `video-ai doctor` | none | built in | Check your machine; see below |

A few examples:

```bash
video-ai render --size 1920x1080 video page.html out.mp4
video-ai voice narrate beats.json voice/
video-ai capture web http://localhost:3000 clips/app
```

These run the same scripts you would run by hand, so the arguments are the ones in each skill's `SKILL.md`.

## Check your machine with `doctor`

```bash
video-ai doctor
```

`doctor` checks what the scripts need up front, so a missing tool shows up before a render rather than halfway through one. It runs four checks:

| Check | Passes when |
|---|---|
| `python` | Python is 3.10 or newer |
| `ffmpeg` | both `ffmpeg` and `ffprobe` are on your `PATH` |
| `playwright` | the `playwright` Python package can be imported |
| `chrome` | a browser is found (see below) |

For `chrome`, `doctor` looks, in order, at the `CHROME` environment variable (it must point at a file that exists), then Playwright's Chromium, then Google Chrome or Chromium in the usual macOS and Linux locations.

### Read the output

Each check prints one line, `ok` or `MISSING`, with what it found. A `MISSING` line is followed by a `fix:` line with the command to run:

```text
ok      python: Python 3.12.4
MISSING ffmpeg: ffprobe not on PATH
        fix: brew install ffmpeg (macOS) or apt-get install ffmpeg (Debian/Ubuntu)
1 problem(s) found
```

Run the fix, then run `doctor` again. When every check passes it prints `all good`.

`doctor` exits with status 0 when everything passes and 1 when any check fails, so you can use it in a script or CI step.

| Failure | Fix it prints |
|---|---|
| `python` | Install Python 3.10 or newer |
| `ffmpeg` or `ffprobe` missing | `brew install ffmpeg`, or `apt-get install ffmpeg` |
| `playwright` not importable | `pip install playwright` |
| `chrome` not found | `playwright install chromium`, install Google Chrome, or set `CHROME=/path/to/chrome` |
| `CHROME` set to a missing file | Fix or unset `CHROME` |

`doctor` doesn't check for DaVinci Resolve, which only `video-pro` needs.
