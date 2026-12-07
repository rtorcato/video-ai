---
title: Companion skills
description: Third-party skills from the ffmpeg-skill author that sit next to video-ai. Listed here, not bundled.
---

# Companion skills

:::warning Not screened by us. Review before installing.
These are third-party skills. video-ai does not bundle, vendor or install any of them, and we have not screened them. Read the source of each one before you add it to your agent.

The one exception is [`ffmpeg-skill`](https://github.com/kajisho5/ffmpeg-skill) itself, which passed a security screen with edits, pinned to a single commit. That result covers `ffmpeg-skill` only, not the skills below.
:::

[`ffmpeg-skill`](https://github.com/kajisho5/ffmpeg-skill) is a set of ffmpeg tools an agent can call without writing raw ffmpeg. The skills below are by the same author and all depend on it. They are not part of video-ai, and video-ai does not call into them. Install `ffmpeg-skill` first if you try one.

| Skill | What it does | Where it overlaps video-ai |
| --- | --- | --- |
| [`video-production-agent`](https://github.com/kajisho5/video-production-agent) | Plans and runs a whole media job, deciding cut points and approving the result, through `ffmpeg-skill` and other skills. | Similar ground to our beat and render pipeline (`video-basic`). |
| [`video-editing-skill`](https://github.com/kajisho5/video-editing-skill) | Runs typed edit requests deterministically and validates the output. | Similar ground to our beat and render pipeline. |
| [`remotion-ffmpeg-skill`](https://github.com/kajisho5/remotion-ffmpeg-skill) | Renders Remotion motion graphics onto a real recording, measured from the footage, with a verified output. | Complements the [Remotion guide](guides/remotion.md); we do not ship a Remotion skill. |
| [`motion-graphics-skill`](https://github.com/kajisho5/motion-graphics-skill) | Renders motion graphics onto video deterministically. | Our styles draw graphics in HTML instead. |
| [`color-grading-skill`](https://github.com/kajisho5/color-grading-skill) | Runs typed colour-grading operations deterministically. | None. We leave grading to DaVinci Resolve in `video-pro`. |
| [`subtitle-skill`](https://github.com/kajisho5/subtitle-skill) | Generates SRT and WebVTT subtitles and burns them into video. | Overlaps `subs.py` in `video-basic`. |
| [`qc-skill`](https://github.com/kajisho5/qc-skill) | Checks video, audio, subtitle and delivery files against typed rules. | Overlaps `check.py` in `video-basic`. |
| [`media-analysis-skill`](https://github.com/kajisho5/media-analysis-skill) | Measures media files locally with ffprobe and ffmpeg and returns structured observations. | None. |

## Before you install one

- Read the repository, including install scripts and any MCP server it registers.
- Pin to a commit you reviewed rather than a moving branch or an unpinned `npx` command.
- Treat an agent skill as code that runs with your permissions.
