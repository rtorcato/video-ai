# Changelog

## Unreleased

### Added
- `video-basic` guide for making a video with only your current AI plan (`references/no-credits.md`): what it can and can't make, what ChatGPT, Google and Claude plans add (checked 28 December 2026), how to bring files in and how to brief the agent.
- `video-basic` accepts generated files from any tool: `clips.json` takes `source: "generated"` with `tool` (required), `model`, `prompt`, `credits_spent` and `realistic`, and stills (`.png`, `.jpg`, `.webp`) as clips. `PUBLISH.md` reminds you about YouTube's AI disclosure rule when a generated file may look real. See `docs/CLIPS.md`.
- `video-basic` motion and kinetic type guide (`references/motion.md`): type pairing, graphics, 19 tested `render(t)` recipes, talking-head rules and pitfalls. Playfair Display Italic (OFL) is vendored with the other fonts.
- `video-basic` overlay style B, Broadsheet (`overlay_style_broadsheet.js`): light editorial paper cards with an ink top rule, Newsreader serif (OFL, newly vendored) with the current word italic, underlined 4 px and emerald, a thin-line waveform, a printed-photo screen inset, numbered ring nodes and a full paper chapter page. Same five overlays and timeline as style A; choose it with `overlayStyle.style: "broadsheet"`. Docs in `docs/OVERLAY-STYLES.md`.
- `video-basic` overlay style C, Signal (`overlay_style_signal.js`): bold flat look with lime and black, Archivo 900 wide caps, a pill per caption word with a bigger lime current-word pill, hard offset shadows, 250 ms scale pop, and a full lime chapter screen with a circular speaker cut-out. No blur, glow, transparency or gradients (tested). Choose it with `overlayStyle.style: "signal"`. Docs in `docs/OVERLAY-STYLES.md`.
- `video-pro` CapCut export: `make_fcpxml.py --capcut` writes `<project>-<kind>-capcut.fcpxml` and turns each PNG sequence into a PNG-in-MOV with alpha, since CapCut imports PNG sequences as one still and shows ffmpeg ProRes 4444 alpha as black. Guide in `docs/EDITING-CAPCUT.md`.
- Vertical (9:16) layouts for the default page and all six `video-basic` styles: `--size 1080x1920` (any size taller than wide) lays the page out on a 1080x1920 stage inside the Shorts/Reels/TikTok safe area, with camera beats stacked (camera on top, graphics below; `stack` beat mode in `beats.schema.json`). `render.py check` gains a `safe-zone` rule on the vertical stage, burned-in captions move clear of the platform UI, and CI checks every template at 9:16.
- `video-basic` skill: one HTML page rendered to an MP4 with Playwright and ffmpeg, with a shared style guide and starter page.
- `video-pro` skill: layered DaVinci Resolve package (FCPXML timeline, camera/graphics/caption layers as PNG sequences, beat markers with the script) and the torcato.dev showcase as a starter.
- `Yellow Pill` Fusion title template with an installer for macOS, Linux and Windows.
- Examples: homelab-nut explainer (pro).
- Three visual styles for `video-basic`, as `templates/<style>/index.html`: Ledger (flat editorial), Prompt (terminal-first) and Walkthrough (step-by-step phone how-to). Each has dark and light themes, reads `brand.json` (including an exact per-style token block), and is documented in the style guide with README stills.
- Gameshow style for `video-basic` (`templates/gameshow/index.html`): a quiz-show explainer with title, question number, question, countdown, reveal and score beats, dark and light themes, `brand.json` support, a style-guide row and a README still.
- Orbit style for `video-basic` (`templates/orbit/index.html`): space mission control for launches and feature drops, on the shared homelab-nut beats with a seeded starfield, a ringed planet and orbiting satellite, HUD labels and a mission-log terminal, dark and light themes, `brand.json` support, a style-guide row and a README still.
- Market style for `video-basic` (`templates/market/index.html`): a weeknight finance show with three camera windows, an intraday line chart, diverging sector bars, a 10-day candlestick chart and a stock ticker that scrolls through every beat without resetting. It has its own data-driven finance sample (chart paths are computed from the data), dark and light themes, `brand.json` support, a style-guide row and a README still.
- `video-basic` `render.py` waits for web fonts before the first frame.
- `scripts/export_remotion.py`: optional export of a finished video-basic or video-pro page as a minimal Remotion project, documented in `docs/REMOTION.md`. The default render path still needs no Remotion.
- `docs/COPY-A-STYLE.md`: how to turn a video style you like into a worksheet, `brand.json`, style brief and prompt, and what you can and can't copy.
- `docs/ADD-A-STYLE.md`: how to add a new `video-basic` style (board, template copy, tokens and contrast, beat builders, registering, render and compare), using Ledger as the example.
- One `beats.json` format for every template (the default page, the six styles and video-pro), described by `beats.schema.json` and checked by `beats.py` / `render.py validate`: the shape, plus beats that start at 0 and run back to back with unique ids. Renderers check it before filming and write `beats.js` for the page. CI validates every shipped `beats.json` and runs the unit tests.
- Renders need no network: the style templates' Google Fonts (all SIL OFL) are vendored in `skills/video-basic/scripts/fonts/` by `scripts/vendor_fonts.py`, and `render.py` copies them next to the page. `--offline` fails a render that reaches for the network.
- `render.py video` films 5-second segments in parallel (`--jobs N`) and resumes an interrupted render from the finished segments (`--fresh` starts over).
- CI renders every template, the iPhone example and video-pro with the network blocked, and parses the FCPXML. The iPhone example's stale copy of `render.py` is gone; it uses the skill's.

### Fixed
- `make_fcpxml.py` normalizes the package path, so running it as `make_fcpxml.py ..` no longer writes `source/../media/...` paths into the timeline, and the timeline is written into the package path when it exists on this machine, otherwise into the package next to the script.
