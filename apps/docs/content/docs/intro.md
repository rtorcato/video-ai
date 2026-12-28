---
title: Introduction
slug: /docs
description: Agent skills that turn a software project into an explainer or showcase video, rendered from HTML with headless Chrome and ffmpeg.
---

# Introduction

video-ai is a set of agent skills for making explainer and showcase videos for software projects: a talking head and animated UI cards. They're built for Claude and work with any agent that reads `SKILL.md` skills.

Everything renders from HTML with headless Chrome and ffmpeg. You don't need a Remotion license or Adobe.

## Two ways to make a video

- **With the AI plan you already have.** This is the default. Your agent writes the page, your machine renders it, and no paid video credits are spent. Your plan's usual limits still apply. See [A video without paid credits](guides/no-credits.md).
- **With Higgsfield credits.** Optional. The same page, plus a few generated shots for what HTML can't draw. You see the price and say yes before each one. See [video-generate](skills/video-generate.md).

## The skills

| Skill | What you get | Edit it in |
|---|---|---|
| [`video-basic`](skills/video-basic.md) | One finished MP4 from a single HTML page | The HTML, then re-render |
| [`video-pro`](skills/video-pro.md) | A layered timeline (FCPXML) for DaVinci Resolve or CapCut: camera, graphics and caption tracks, with Fusion title templates (Resolve only) for editable text | DaVinci Resolve (free) or CapCut |
| [`video-capture`](skills/video-capture.md) | The real web UI (Playwright) and real terminal output, filmed as clips and frame sequences a card can show | Nothing extra |
| [`video-voice`](skills/video-voice.md) | Narration for either skill, with beats retimed to the spoken words and a ducked music bed | Nothing extra |
| [`video-generate`](skills/video-generate.md) | Optional: a clip or a still made with your Higgsfield credits, after you say yes to the price | Your Higgsfield account and its CLI |

## The `video-ai` command

If you want one entry point, install the optional [`video-ai` command](./cli.md):

```bash
uv tool install git+https://github.com/rtorcato/video-ai
video-ai doctor
```

`doctor` checks Python, ffmpeg, Playwright and a browser before you render. The other commands run the skills' scripts: `render`, `validate`, `subs`, `clips`, `review`, `compose`, `grade`, `pro`, `voice` and `capture`. The skills work without it.

## Where to go next

- [Install](install.md) the skills and what they need on your machine.
- [How it works](how-it-works.md): beats, one page, filming and the editable timeline.
- [Styles](/styles): pick a look per video. Seven ship with `video-basic`.
- [Adding a new style](guides/adding-a-style.md), if none of them fit.
