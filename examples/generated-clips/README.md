# Generated files (video-basic, overlay styles)

How a file from an AI tool goes into a video: list it in `clips.json` with `"source": "generated"`, then show it with the `clip` overlay. See [Clips and B-roll](../../docs/CLIPS.md).

**Nothing here was generated.** The two stills in `clips/` are drawings we made, standing in for your files, so no tool was called and no credits were spent. The video still tags them "AI generated", because that is what the overlay does for a generated file of your own.

| File | What it holds |
|---|---|
| `clips.json` | The two entries: `tool` (required), `prompt`, `credits_spent`, licence and on-screen credit |
| `beats.json` | When each shows: one full screen, one inset. Its `overlayStyle.clips` is the same array as in `clips.json` |
| `clips/` | The stills (`.png`), with the drawings they came from (`.svg`) |
| `index.html` | The `overlay-clips` template page |

## Render

```sh
python3 ../../skills/video-basic/scripts/clips.py check clips.json
python3 ../../skills/video-basic/scripts/render.py --offline video index.html out.mp4
```

`render.py video` runs the same check first and stops on a file you may not use. To use your own files, replace the stills, then set each entry's `tool`, `prompt`, `licence` and `credit` in both JSON files. Leave `licence` as `unknown` until you know you may use the file.

A short video file works too: cut it with `clips.py trim`, turn the cut into frames, and give the segment `frames` in place of `image` (see [Overlay styles](../../docs/OVERLAY-STYLES.md#clips-and-source-cards)).
