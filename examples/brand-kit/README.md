# brand-kit: a brand in one command (video-basic, Ledger style, 16:9 and 9:16)

A 43-second explainer for [brand-kit](https://github.com/rtorcato/brand-kit), in the **Ledger** style (flat editorial, numbered sections on a column grid). The same `beats.json` renders at 1920x1080 and at 1080x1920 with narration, burned-in captions and `subs.srt` / `subs.vtt`.

The video generates a brand for a made-up project, **tidepool** (`@acme/tidepool`, "Tide tables for kayakers."). `brand/` holds the four PNGs brand-kit really produced for it with `npx @rtorcato/brand-kit --accent '#0ea5a4'` (brand-kit 1.2.0, 2026-12-01, `rsvg-convert` for the PNGs). tidepool is not a real package.

## What is real

- The command and the file list in the terminal beat are brand-kit's real output, shortened to five of the ten lines it printed.
- The banner, mobile banner, social card and favicon on screen are those generated files, unedited.
- Every claim comes from the public [brand-kit README](https://github.com/rtorcato/brand-kit#readme) and [docs](https://docs.torcato.dev/brand-kit/):

| Beat | What it says | Source |
|---|---|---|
| Intro | Banner, social card and favicon for any repo | README title line |
| Step one | One `npx @rtorcato/brand-kit` run; name from `package.json`, tagline from `--tagline` or the `package.json` description; `--accent` sets the colour | README, *Where the name, tagline and accent come from* |
| Step two | Banner 1280×320, mobile banner 1280×786, social card 1280×640, favicon 512×512; SVG sources rendered to PNG so they can be recoloured or retitled | README, *What you get* and intro |
| Step three | `--update` rewrites changed sources, `render` re-renders stale PNGs, `doctor --strict` exits 1 on warnings (for CI) | README, usage block |
| Outro | No install needed; PNG rendering needs `rsvg-convert` | README |

## What is a placeholder

- tidepool and its sample numbers are invented for the demo.
- The narration is synthetic: macOS `say` with its default voice, timed with `voice.py retime`. The committed `beats.json` timings match that voice.
- The page is the Ledger template plus one added `assets` layout (the three images) and the tidepool teal as the accent.

## Render

```sh
bash make.sh /path/to/scratch
```

Needs Python 3 with `playwright`, Chrome (or `CHROME=/path/to/chrome`), ffmpeg and a local voice. It writes `wide.mp4`, `tall.mp4`, `subs.srt` and `subs.vtt` into the scratch folder. Rendered media isn't committed.
