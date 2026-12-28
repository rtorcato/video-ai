# Overlay styles

Seven motion-graphics overlays for real footage (a talking head, an interview), in a themed look: five for your own material and two for outside material, `clip` and `source`. One timeline drives them, and a theme only adds colours, type and shapes, so a new look never touches the timing code. Styles **A, Graphite**, **B, Broadsheet** and **C, Signal** ship now.

| Overlay | What it shows | Speaker is pushed |
|---|---|---|
| `caption` | Words appear on their transcript timestamps; the current word is accented, underlined and lifted; a waveform follows the real audio | right |
| `inset` | A screen recording (or a placeholder), tilted, with an optional data badge | left |
| `lower` | Name, role and a tag | centred |
| `diagram` | Three ring-icon nodes on a dotted connector with travelling dots | right |
| `chapter` | The footage blurs and darkens behind a big title | centred |
| `clip` | A short outside clip cut into the edit, full-bleed or as a tilted inset, with its credit and licence | centred (full), left (inset) |
| `source` | An article screenshot or a typeset quote with highlighted phrases and a source line | right (article), right or centred (quote) |

Plain HTML and CSS, rendered with headless Chrome by `render.py` like every other `video-basic` page. Nothing in it comes from a reference video: the icons are hand-drawn SVG and the fonts are SIL OFL.

## Use it

Copy `skills/video-basic/templates/overlay-styles/` (the page and its `beats.json`) next to your footage. `render.py` copies the engine, the theme and the fonts beside the page.

0. Pick the look with `overlayStyle.style`: `"graphite"` (A), `"broadsheet"` (B) or `"signal"` (C). The page loads all three themes.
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

## Style C, Signal

Bold and flat, the loudest of the three: it suits Shorts-style clips more than a 15-minute interview. Lime `#D4FF3A`, black `#0B0B0B`, white, and `#4A4A4A` for the unplayed part of the waveform. **No blur, glow, transparency or gradients**: `tests/test_overlay_style_signal.py` fails if any appear in the source or in what is rendered, mid-motion included. Archivo 900 at 125% width in capitals for words and titles, Space Mono bold for tags and numbers. Pills and circles, 4-6 px black outlines, hard 10-16 px offset shadows, 2-12° tilts.

- **Caption**: every word is its own pill and appears on its transcript timestamp; upcoming words are not drawn. The current word is a bigger lime pill with a hard shadow and a tilt (size and tilt change, so it is not colour alone); spoken words are white pills, lime when `key: true`. The waveform sits in a black pill with a lime mic; the played part is lime.
- **Inset**: a thick black frame with a lime offset shadow, tilted 3.5°, and a lime sticker circle for `badge`.
- **Lower**: black name tile with a lime hard shadow, a lime role pill and an optional white `tag` pill.
- **Diagram**: a lime card, black bar and chevrons between three circular nodes.
- **Chapter**: a full lime screen that opens as a circle, a huge numeral, a black `CHAPTER 02 / 05` pill, and a circular cut-out of the speaker (`still` image, else the footage frame at the chapter's start; `focus` sets its position, default `50% 10%`).
- **Motion**: 250 ms scale 0.8 to 1 with a slight overshoot, 200 ms scale out; nothing fades.
- **Contrast**: black on lime and lime on black are 17.0:1; black on white 19.8:1. The unplayed waveform grey is decoration.
- CJK text falls back to `Noto Sans SC` Black (OFL, not vendored). Capitals and italics do not exist there, so nothing is faked.

## Fonts and licences

All SIL Open Font License 1.1, vendored in `skills/video-basic/scripts/fonts/` with each family's `OFL.txt`; `render.py` copies them beside the page, so a render needs no network.

| Family | Used for | Licence |
|---|---|---|
| Instrument Serif (new) | Words, titles, names; italic for the accent word | OFL 1.1, Copyright 2022 The Instrument Serif Project Authors ([`fonts/instrumentserif/OFL.txt`](../skills/video-basic/scripts/fonts/instrumentserif/OFL.txt)) |
| Newsreader (new, style B) | Words, titles, names; italic for the current word | OFL 1.1, Copyright 2020 The Newsreader Project Authors ([`fonts/newsreader/OFL.txt`](../skills/video-basic/scripts/fonts/newsreader/OFL.txt)) |
| Inter Tight, IBM Plex Mono (style B) | Kickers and labels, caps at 0.16-0.18em; timecodes and figures | OFL 1.1 |
| Archivo (900, 125% width), Space Mono (style C) | Words, titles; tags and numbers | OFL 1.1 |
| Space Grotesk | Labels, caps at 0.14em | OFL 1.1 |
| JetBrains Mono | Numbers, chapter index | OFL 1.1 |

Chinese, Japanese and Korean text: the serif stack ends in `Noto Serif SC` and the label stack in `Noto Sans SC` (both OFL), which are not vendored yet because of their size. Install them locally, or the text falls back to the system fonts.

## Add another theme

A theme is one file, `overlay_style_<name>.js`: it calls `OverlayStyles.theme(name, { glass, css, components, footageFx })`, where `components` has one function per overlay (`lower`, `caption`, `inset`, `diagram`, `chapter`) returning HTML for a moment in time. Copy `overlay_style_graphite.js`. The engine supplies the timeline, framing, enter and exit envelopes, the word timing, the audio level and the footage frame, so a theme only draws. Load it after `overlay_styles.js` in the page and set `"style"`. A theme with transparent cards passes `glass: { ..., a }` and is held to the 0.84 floor; a theme with solid cards passes `glass: null`.

## Clips and source cards

Two overlays show other people's material. They carry the credit and the source on screen and keep the material short. **Whether a clip or a quote is fair use is your call for each video; the tool never decides it.** This is not legal advice. Where clips come from: [Clips and B-roll](CLIPS.md). Placeholder pictures and pages are drawn by the tool, so a demo uses no outside material. Start from `skills/video-basic/templates/overlay-clips/` (the page and its `beats.json`, which holds one of each).

### `clip`

```json
{ "type": "clip", "start": 20, "end": 25, "layout": "full", "clip": "server-hall", "clipAudio": "mute",
  "frames": { "frames": "clip/%05d.jpg", "fps": 30, "count": 150 } }
```

| Field | Use |
|---|---|
| `clip` | An `id` from `clips.json`. Put the manifest's `clips` array in `overlayStyle.clips` and the segment takes its `credit` and `licence` from it. |
| `credit`, `licence` | Set them on the segment to override the manifest, or to skip it. **`credit` is required: no credit, no render.** `create()` throws and `OverlayStyles.validate(config)` lists the reasons. The licence is shown in words ("Pexels licence", "Public domain", "CC BY 4.0", "Fair use · commentary" for `fair-use-claim`, "AI generated" for your own generated file from `clips.json`); `licenceLabel` sets your own. |
| `layout` | `full` (default) or `inset`. Inset when the speaker is reacting to the clip, full when the clip carries the story. |
| `frames` or `image` | The picture: a frame sequence (`{ "frames": "clip/%05d.jpg", "fps": 30, "count": N }`, made from the trimmed clip with `ffmpeg -i clips/.cache/<file>.mp4 clip/%05d.jpg`) or a still. With neither, a drawn placeholder. |
| `clipAudio` | `mute` (default) or `duck`. `OV.audioPlan` lists each clip with its mode; `duck` is -18 dB under the voice, for example `ffmpeg ... -filter_complex "[1:a]volume=-18dB[c]; [0:a][c]amix"` over the same range. The page draws the picture only. |

The original `url` stays in `clips.json` and is never shown. Clips run 3-8 s, default 5 s; the lint warns above 8 s.

- **Full-bleed**: a hard cut to the clip and a hard cut back, with no fade. The speaker's audio keeps running. The credit appears 300 ms after the cut and stays until the cut back.
- **Inset**: enters like the v1 screen inset; the speaker is punched in to 150% and pushed left (`framing` 100). The credit and licence sit under the frame.
- **A**: corner brackets 60-70 px in from the edges, a soft dark vignette, a glass chip (violet dot, "ARCHIVE CLIP", Instrument Serif credit, mono licence); inset in a violet-edged frame tilted `rotateY(-16deg) rotateX(5deg)`.
- **B**: a white paper tab with a 10 px emerald bar, "ARCHIVE" kicker, italic Newsreader credit and the licence in mono behind a hairline; inset as a printed photo at -2.4° with an "ARCHIVE" caption.
- **C**: a lime "● CLIP" pill, a black Archivo credit pill with an 8 px lime offset shadow, the licence as a white pill at -2°; inset in a black frame at 3.5° with a lime offset shadow and a "CLIP" sticker.

### `source`

```json
{ "type": "source", "start": 30, "end": 35, "kind": "article", "source": "Example News, 12 Oct 2026",
  "image": "article.png", "highlights": [[120, 340, 520, 44], [120, 392, 380, 44]] }
{ "type": "source", "start": 44, "end": 49, "kind": "quote", "source": "Keynote transcript, example.com",
  "org": "Company Name", "date": "12 October 2026", "who": "Name, Role",
  "text": "We think most of the work will happen on the device, not in a data centre.", "highlights": ["on the device"] }
```

| Field | Use |
|---|---|
| `kind` | `article` (a screenshot) or `quote` (typeset). |
| `source` | The line shown on every card, "Source: Example News, 12 Oct 2026". **Required**: no source line, no render. |
| `image`, `highlights` | Article: the screenshot, and highlight boxes `[x, y, w, h]` in image pixels. The screenshot is shown as published; the tool only adds marks on top. Capture body text at 28 px or more at 1080p (1.5-2x zoom, or crop to the paragraph). |
| `paragraphs`, `headline`, `outlet`, `date`, `url`, `section`, `byline` | Article with no screenshot: a neutral page is drawn and `highlights` are phrases found in `paragraphs`. |
| `text`, `highlights` | Quote: the text (about 30 words at most; the lint warns above) and the phrases to mark. `org`, `date` and `who` fill the header and attribution. |
| `sentence` | Optional: the highlighted sentence, used for the hold time below. |

**At most 2 highlights per card**, and each phrase must be in the text; both are refused at create time. Marked phrases never break across lines.

- **Motion**: the card enters like the v1 cards (A fade, rise and blur; B slide-up with the rules drawing; C scale with overshoot). 600 ms after it lands each highlight sweeps left to right over 400 ms, one after another, 300 ms apart. Hold = 2 s + 0.35 s per word of the highlighted sentence, 4-8 s in all (`OverlayStyles.sourceHold(segment)`; the lint warns when a card is shorter). Exit 200 ms.
- **A**: article in a glass frame at `rotateY(6deg)`, quote as a glass card over the footage (speaker pushed right). Highlight: solid violet `#A898FF` marker with a soft glow, ink `#121317` on it (7.6:1).
- **B**: article as a white print at -1.6°; quote as a full paper page `#F3F4F2` between ink rules with a big emerald open-quote. Highlight: mint `#C4E8D6` with a 4 px emerald `#0B7A55` underline, ink on mint 13.6:1.
- **C**: article in a black frame at -2° with a hard shadow; quote on a black page with a lime open-quote and white Archivo text. Highlight: lime `#D4FF3A` pill with a 3 px black outline, black on lime 17.0:1.
- New contrast pairs, computed: B emerald kicker on `#F3F4F2` 4.84:1 and on white 5.34:1, B mono `#5A5F69` on `#F3F4F2` 5.81:1, A licence `#A9AAB6` on glass 8.06:1. The A glass stays at 0.84 opacity or more here too, and C stays flat.
