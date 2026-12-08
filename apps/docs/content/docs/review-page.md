---
title: Review page
description: After a render, open one offline page to see the checks, scrub the timeline, and send precise changes back to the agent.
---

# Review page

After a render, the agent can write a **review page**: one HTML file that shows what it made and lets you send changes back without describing them from memory. It works with `video-basic`, runs from `file://`, and makes no network calls: fonts and data are inlined, nothing is uploaded.

![The review page: sources and steps on the left, the render with a safe-area overlay in the middle, the selected beat and the instruction on the right, and the timeline along the bottom.](/img/review-page.png)

**[Try the demo](pathname:///demo/review/index.html)**: the real review page for an 8-second sample render, hosted here. It is static and makes no network calls; the two sample videos (about 1 MB together) load from this site.

## Open it

Ask the agent to "open the review page" after a render, or run it yourself from the video's folder:

```bash
python3 render.py review index.html --open
```

It writes `review.html` next to the page. Before it does, it runs `check` at 1920x1080 and at 1080x1920, so the results are fresh (add `--no-check` to skip them; the step then shows as *not run*). It finds the MP4s next to the page and in `out/`; a file with `9x16` in its name is the vertical render. Name them yourself with `--video 16:9=out/a.mp4 --video 9:16=out/b.mp4`. Without a video it shows the frame grabs instead.

The page follows your OS theme and falls back to dark. The sun/moon button switches it.

## What each panel shows

| Panel | What it shows |
|---|---|
| **Sources** (left) | `beats.json`, the page, any voice-over audio and the bundled fonts. |
| **Steps** (left) | Validate, voice, each render, captions, check and publish, each marked pass, fail or *not run*. Open **check** to see every rule with its pass and fail counts; click a failing rule to jump to the frame and the beat or caption it hit. |
| **Preview** (middle) | The rendered video at **16:9**, **9:16** or **both** side by side. The overlay marks the title-safe area at 16:9 and, at 9:16, the top, bottom and button rail that Shorts, Reels and TikTok cover: the same zones `check` enforces. |
| **Frame strip** | One frame per beat. A red mark means a check failed inside that beat. |
| **Timeline** (bottom) | Beats, voice-over lines, captions and the check frames on one timeline. Click to select, press and drag to scrub. `Space` plays, `←` `→` step a frame, `[` `]` jump a beat. |

## Send a change back

1. Click a beat, a caption or a clip on the timeline. The right side shows its time, its path in `beats.json`, its voice-over line and any failed checks.
2. Type what should change, or click a chip, then **Add to the instruction**. Add as many as you like; a ✎ on the timeline marks the items you changed.
3. The page builds one instruction: which `beats.json` to edit, each item with its time and text, and the commands that re-render **both** sizes and re-check them.
4. **Copy the instruction** (or press `C`) and paste it into the agent's chat.

The agent edits `beats.json`, runs the commands, opens a fresh review page and reports what `check` found. The page itself never changes your files.
