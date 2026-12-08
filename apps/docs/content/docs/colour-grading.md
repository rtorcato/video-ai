---
title: Colour grading
description: Apply a .cube LUT, a built-in look or basic corrections to a finished video, for the whole video or beat by beat, and check the grade didn't clip or crush it.
---

# Colour grading

`grade.py` colour-grades a finished video with ffmpeg. It is the last step: render, compose and mux the voice first, then grade. The audio is copied untouched. It lives in `video-basic` and uses only the standard library and ffmpeg.

## Grade a clip

```bash
python3 render.py grade apply final.mp4 graded.mp4 --look warm --exposure 0.3
python3 render.py grade apply final.mp4 graded.mp4 --lut brand.cube --strength 0.7
```

| Option | Meaning |
|---|---|
| `--look` | `neutral`, `warm`, `cool` or `high-contrast`. |
| `--lut FILE.cube` | Your own 3D LUT. Only local files; nothing is downloaded. |
| `--strength S` | 0 to 1, how much of the grade to mix in. Default 1. |
| `--exposure EV` | Stops, -3 to 3. |
| `--contrast C` | Multiplier, 0.5 to 2. |
| `--saturation S` | Multiplier, 0 to 3. |
| `--warmth W` | White balance, -1 (cool) to 1 (warm). |

Explicit options adjust the look: `--look warm --warmth 0.8` is a warmer warm.

## Grade beat by beat

Add a `grade` object to `beats.json`, at the top for the whole video and on any beat to replace it there:

```json
{
  "grade": { "look": "warm", "strength": 0.6 },
  "beats": [
    { "id": "b1", "start": 0, "end": 8, "text": "..." },
    { "id": "b2", "start": 8, "end": 14, "text": "...", "grade": { "lut": "luts/night.cube" } },
    { "id": "b3", "start": 14, "end": 20, "text": "...", "grade": { "look": "neutral" } }
  ]
}
```

```bash
python3 render.py grade apply final.mp4 graded.mp4 --beats beats.json
```

Relative LUT paths resolve from the folder of `beats.json`. `render.py validate` checks the `grade` fields. A grade given on the command line grades the whole clip and ignores the ones in `beats.json`.

## Check the result

`apply` compares sampled frames of the graded video with the input and warns where the grade clipped highlights or crushed blacks by more than 2% of the frame. To run the same check alone:

```bash
python3 render.py grade check graded.mp4 --against final.mp4
```

It exits 1 on a failure. Without `--against` it only reports the clipped and crushed share of each frame, since a dark style crushes blacks on purpose.

Look at a still before you deliver: the check catches clipping, not taste.
