---
title: Install
description: Add the video-ai skills to your agent, and install what they need on your machine.
---

# Install

There are two ways to make a video: [with only the AI plan you already have](guides/no-credits.md), or with a few extra shots from [your Higgsfield credits](skills/video-generate.md). The install is the same, and nothing here costs credits.

```bash
npx skills add rtorcato/video-ai
```

That works with Claude Code and any agent the skills CLI supports. To add one skill only:

```bash
npx skills add rtorcato/video-ai --skill video-basic
```

In Claude Code you can install it as a plugin instead:

```text
/plugin marketplace add rtorcato/video-ai
/plugin install video-ai@video-ai
```

Or copy a folder from [`skills/`](https://github.com/rtorcato/video-ai/tree/main/skills) into your agent's skills directory (for Claude Code: `~/.claude/skills/`). On claude.ai, zip a skill folder and upload it in the skills settings.

## Update

video-ai has no version numbers. An install gets what's on `main` that day, and updating gets what's on `main` now. Use the line that matches how you installed it.

**`npx skills add`:** it asks whether to update this project's skills or your global ones.

```bash
npx skills@latest update --source rtorcato/video-ai
```

**The Claude Code plugin:** run both, then `/reload-plugins` or start a new session.

```bash
claude plugin marketplace update video-ai
claude plugin update video-ai@video-ai
```

**A copied folder:** delete the old folder and copy the new one. **On claude.ai:** zip the new folder and upload it in place of the old skill.

**The `video-ai` command:** run the line for the tool you installed it with.

```bash
uv tool upgrade video-ai --reinstall   # installed with uv
pipx reinstall video-ai                # installed with pipx
```

Don't use `pipx upgrade`: the version number never changes, so it says you already have the latest.

If you installed the command from a checkout (`uv tool install .`), run `git pull` there, then `uv tool install --reinstall .`.

## What the skills need

- **Python 3 and Playwright:** `pip install playwright && playwright install chromium`, or let it use your installed Google Chrome.
- **ffmpeg:** `brew install ffmpeg`.
- **For `video-pro`:** a video editor that imports FCPXML: [DaVinci Resolve](https://www.blackmagicdesign.com/products/davinciresolve) (the free version is enough) or CapCut. See [Choose your editor](guides/choose-your-editor.md).

## Optional: the `video-ai` command

If you'd like one command that lists and runs every script, and checks your machine before you render, install it with [uv](https://docs.astral.sh/uv/) or [pipx](https://pipx.pypa.io/):

```bash
uv tool install git+https://github.com/rtorcato/video-ai
video-ai doctor
```

`video-ai doctor` checks Python, ffmpeg, Playwright and a browser, and prints a fix for anything missing. The other commands are `render`, `validate`, `subs`, `clips`, `review`, `compose`, `grade`, `pro`, `voice` and `capture`; the [CLI page](./cli.md) has the full map. The skills never need the command.

## Check it works

Work in a scratch folder, not in the repo. Copy the contents of `skills/video-basic/scripts/` (the scripts and `fonts/`) and a template's `index.html` and `beats.json` into it, then:

```bash
python3 render.py stills index.html 4.0 12.5 20.0   # PNG stills at those seconds
python3 render.py check index.html                  # pass/fail: overflow, contrast, determinism
python3 render.py --offline video index.html out.mp4
```

Look at the stills before the full render.

`check` ignores transitions: off-canvas text counts only if it is still off the canvas half a second later, and low contrast only if it also shows half a second before or after. A label sliding in at a beat start, or text mid-fade, passes.
