# Overlay styles

Five motion-graphics overlays for real footage (a talking head, an interview), in a themed look. One timeline drives them, and a theme only adds colours, type and shapes, so a new look never touches the timing code. Styles **A, Graphite** and **B, Broadsheet** ship now; **C, Signal** is a theme on the same engine.

| Overlay | What it shows | Speaker is pushed |
|---|---|---|
| `caption` | Words appear on their transcript timestamps; the current word is accented, underlined and lifted; a waveform follows the real audio | right |
| `inset` | A screen recording (or a placeholder), tilted, with an optional data badge | left |
| `lower` | Name, role and a tag | centred |
| `diagram` | Three ring-icon nodes on a dotted connector with travelling dots | right |
| `chapter` | The footage blurs and darkens behind a big title | centred |

Plain HTML and CSS, rendered with headless Chrome by `render.py` like every other `video-basic` page. Nothing in it comes from a reference video: the icons are hand-drawn SVG and the fonts are SIL OFL.

## Use it

Copy `skills/video-basic/templates/overlay-styles/` (the page and its `beats.json`) next to your footage. `render.py` copies the engine, the theme and the fonts beside the page.

0. Pick the look with `overlayStyle.style`: `"graphite"` (A) or `"broadsheet"` (B). The page loads both themes.
1. Put the footage next to the page and point `overlayStyle.footage` at it: `{ "image": "shot.jpg" }`, or a frame sequence `{ "frames": "src/%05d.jpg", "fps": 30, "count": 1260 }`. With none, a flat placeholder scene is drawn.
2. Fill the waveform from the real audio: `python3 skills/video-basic/scripts/overlay_rms.py talk.m4a --into beats.json` writes `overlayStyle.rms` (one level per frame).
3. Edit `overlayStyle.segments` (below), then look before you render: `python3 render.py stills index.html 10.5 20 29` and `python3 render.py check index.html`.
4. `python3 render.py video index.html out.mp4`, then add the audio: `ffmpeg -i out.mp4 -i talk.m4a -map 0:v -map 1:a -c:v copy -c:a aac -shortest final.mp4`.

`render.py video` draws the picture only; the page holds no audio. 16:9 only for now (the page declares `1920x1080`).

## The timeline

`overlayStyle` in `beats.json` (times are seconds from the start of the video):

```json
{ "style": "graphite", "fps": 30, "duration": 42, "punch": 1.5,
  "fade": { "in": 0.4, "out": 0.6 },
  "segments": [
    { "type": "lower", "start": 1, "end": 5.5, "framing": 50, "name": "Guest Name", "role": "Role or title", "tag": "EP 14" },
    { "type": "caption", "start": 9, "end": 14.5, "framing": 0, "label": "Live caption",
      "words": [ { "at": 9.45, "w": "So" }, { "at": 11.31, "w": "changes?", "key": true } ] },
    { "type": "inset", "start": 18, "end": 23.5, "framing": 100, "image": "screen.png", "url": "app.example/report",
      "badge": { "value": "+3.5%", "label": "since May" } },
    { "type": "diagram", "start": 27, "end": 32.5, "framing": 0, "title": "Three steps,", "accent": "one path",
      "nodes": [ { "icon": "plan", "label": "Research" }, { "icon": "doc", "label": "Apply" }, { "icon": "home", "label": "Arrive" } ] },
    { "type": "chapter", "start": 36, "end": 39.6, "framing": 50, "index": "02", "total": "05", "lines": ["The numbers", "behind it"], "label": "Chapter two" }
  ] }
```

- **`punch`**: the zoom on the footage. 1.5 also hides burned-in subtitles; use 1.15 to 1.25 for footage without them.
- **`framing`**: where the speaker sits while the overlay is up. 0 pushes them to the right, 100 to the left, 50 centres them. The footage re-composes 250 ms before the overlay enters and returns after it leaves.
- **Caption words**: `at` is the transcript timestamp in seconds. Keep a card to about 7 words. `key: true` sets a word in italic, and it stays accented once spoken.
- **Timing the engine expects**: one overlay at a time, each held 3 to 6 s, with 8 to 15 s of clean talking head between. Enter 300 to 400 ms, exit 200 ms. The page logs a warning for each break of these (`OV.warnings`); it never stops a render. `minGap` changes the 8 s floor: the shipped sample is a compressed 42 s stretch and sets it to 3.
- Icons for `diagram` nodes: `plan`, `doc`, `home`.

## Style A, Graphite

Glass `rgba(18,19,23,.84)` with a 26 px backdrop blur and a 1 px `rgba(255,255,255,.12)` border; text `#F4F4F6`, labels `#A9AAB6`, accent violet `#A898FF` with a soft glow. 18 px radius, violet corner brackets 9 px outside each card, a screen tilted `rotateY(-16deg) rotateX(5deg)` with a violet edge glow.

**Glass opacity stays at 0.84 or higher.** Violet text on a white wall behind the glass is 4.73:1 at .84 and 3.3:1 at .74, which fails WCAG AA. The engine refuses to register a theme with a lower alpha, and `tests/test_overlay_styles.py` fails if the Graphite file, or the rendered card, drops below it.

The current word never relies on colour alone: it is also underlined and lifted.

## Style B, Broadsheet

Light and editorial. White paper cards `#FFFFFF` with a soft drop shadow and a 6 px ink `#15171B` top rule that draws left to right; captions `#5A5F69`, accent emerald `#0B7A55`, chapter page `#F3F4F2`. Square corners, hairline rules, a thin-line waveform under a rule (played part emerald, the rest grey), the screen set as a printed photo (white border, -2.4° tilt, a `FIG.` caption underneath), outlined ring nodes with numbered dots on a dotted line, and a red dot only as the timecode marker on the caption card.

Motion: cards slide up over 500 ms and the rules draw left to right; exit is 200 ms. The chapter is a full paper page with a big italic emerald numeral and a framed still of the next shot (`still` image, or the footage frame at the chapter's start).

Fields beyond the shared ones: `inset` takes `caption` (the figure caption, default the url), `fig` (default `FIG. 2`); `chapter` takes `still` and `next` (a line under the framed still); `diagram` takes `source` (a small note at the foot of the card); `lower` shows `tag` as a numbered box (`NO.`).

Contrast, computed: emerald on white 5.34:1, emerald on the chapter page 4.84:1, caption grey on white 6.41:1, ink on white 17.9:1. The current word is italic, underlined 4 px and emerald, so it never relies on colour alone; for Chinese, Japanese and Korean text it is underlined and coloured but never set in faux italics. Cards are opaque, so there is no glass opacity to hold, and the theme passes `glass: null`.

## Fonts and licences

All SIL Open Font License 1.1, vendored in `skills/video-basic/scripts/fonts/` with each family's `OFL.txt`; `render.py` copies them beside the page, so a render needs no network.

| Family | Used for | Licence |
|---|---|---|
| Instrument Serif (new) | Words, titles, names; italic for the accent word | OFL 1.1, Copyright 2022 The Instrument Serif Project Authors ([`fonts/instrumentserif/OFL.txt`](../skills/video-basic/scripts/fonts/instrumentserif/OFL.txt)) |
| Newsreader (new, style B) | Words, titles, names; italic for the current word | OFL 1.1, Copyright 2020 The Newsreader Project Authors ([`fonts/newsreader/OFL.txt`](../skills/video-basic/scripts/fonts/newsreader/OFL.txt)) |
| Inter Tight, IBM Plex Mono (style B) | Kickers and labels, caps at 0.16-0.18em; timecodes and figures | OFL 1.1 |
| Space Grotesk | Labels, caps at 0.14em | OFL 1.1 |
| JetBrains Mono | Numbers, chapter index | OFL 1.1 |

Chinese, Japanese and Korean text: the serif stack ends in `Noto Serif SC` and the label stack in `Noto Sans SC` (both OFL), which are not vendored yet because of their size. Install them locally, or the text falls back to the system fonts.

## Add another theme

A theme is one file, `overlay_style_<name>.js`: it calls `OverlayStyles.theme(name, { glass, css, components, footageFx })`, where `components` has one function per overlay (`lower`, `caption`, `inset`, `diagram`, `chapter`) returning HTML for a moment in time. Copy `overlay_style_graphite.js`. The engine supplies the timeline, framing, enter and exit envelopes, the word timing, the audio level and the footage frame, so a theme only draws. Load it after `overlay_styles.js` in the page and set `"style"`. A theme with transparent cards passes `glass: { ..., a }` and is held to the 0.84 floor; a theme with solid cards passes `glass: null`.
