---
title: Install
description: Add the video-ai skills to your agent, and install what they need on your machine.
---

# Install

```bash
npx skills add rtorcato/video-ai
```

That works with Claude Code and any agent the skills CLI supports. To add one skill only:

```bash
npx skills add rtorcato/video-ai --skill video-basic
```

Or copy a folder from [`skills/`](https://github.com/rtorcato/video-ai/tree/main/skills) into your agent's skills directory (for Claude Code: `~/.claude/skills/`). On claude.ai, zip a skill folder and upload it in the skills settings.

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
