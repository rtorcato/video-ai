---
title: How it works
description: From your README to an MP4 or an editable timeline in four steps, all on your machine.
---

# How it works

1. **Beats.** The agent reads your project (README, docs, `brand/`) and writes a script as beats: one idea per scene, with the line you'll say.
2. **One page.** It builds one HTML page whose `render(t)` draws any moment of the video as a pure function of time.
3. **Film it.** Playwright steps the page frame by frame and pipes the frames into ffmpeg.
4. **Ship.** `video-basic` hands you an MP4. `video-pro` renders each layer separately (camera placeholder, graphics with a transparent window, captions) and writes an FCPXML timeline that DaVinci Resolve or CapCut imports with every cut, position and scale in place.

## Two ways to make a video

The four steps need only the AI plan you already have: see [A video without paid credits](guides/no-credits.md). If you want a real-looking shot that HTML can't draw, the optional [video-generate](skills/video-generate.md) skill makes it with your Higgsfield credits, after you say yes to the price.

## After the render

With `video-pro`, you then record yourself reading `SCRIPT.md`, swap your take in for the placeholder (Replace Clip) and edit it like any other project in your editor.

## Your brand

The skills use your project's own brand when they find one (`brand/`, `DESIGN.md`, a logo, a mascot). To set it explicitly, add a `brand.json` with colours, fonts, logo and mascot. The fields are in [the style guide](https://github.com/rtorcato/video-ai/blob/main/skills/video-basic/references/style.md#brand).

## Editing a video

- **video-basic:** you edit the HTML and re-render; the MP4 can't be opened back up. See [Editing a video-basic video](guides/editing-basic.md).
- **video-pro:** you edit the timeline in DaVinci Resolve or CapCut. Not sure which? See [Choose your editor](guides/choose-your-editor.md). Guides: [Editing in DaVinci Resolve](guides/editing-in-resolve.md) and [Editing in CapCut](guides/editing-in-capcut.md). Final Cut Pro is untested: [Editing in Final Cut Pro](guides/editing-in-final-cut-pro.md).

## Examples

[`examples/`](https://github.com/rtorcato/video-ai/tree/main/examples) has the sources of real videos made with these skills.
