"""Subtitles from beats.json: every beat's `vo` line, timed to the beat, as SRT and WebVTT, or as a
caption layer burned into the render.

  python3 render.py subs [beats.json] [--max-chars N] [--out BASE]   -> BASE.srt and BASE.vtt
  python3 render.py --captions video index.html out.mp4             -> the same cues burned in

A beat's line is wrapped at word boundaries to --max-chars per line (default 42), two lines per cue.
A line too long for one cue is split into several, and the beat's time is shared between them by
length, so they read at an even pace. Beats without `vo` get no cue. Cues never overlap: each ends
where the next one starts at the latest. Run it after video-voice retimes the beats, so the cues
match the narration.

The burned-in layer sits bottom centre on the 1920x1080 stage (on the vertical 1080x1920 stage, 34px type, 440px up and at
most 800px wide, clear of the Shorts/Reels/TikTok caption area and button rail) and takes its colours from the page:
the template's panel colour (--panel, --surf or --surface) behind its --ink text, so it follows the
dark and light themes. A page without those variables gets white on near-black. Its font is the page's --sans
(else --mono, else the body font). Pages can override --cap-bg, --cap-ink, --cap-font, --cap-size and
--cap-bottom.
"""
import argparse
import re
from pathlib import Path

MAX_CHARS = 42
MAX_LINES = 2


def wrap(text, max_chars=MAX_CHARS):
    """Greedy word wrap; a single word longer than max_chars gets a line of its own."""
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > max_chars:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}" if cur else word
    if cur:
        lines.append(cur)
    return lines


def clean(vo):
    """The spoken line as subtitle text: no *emphasis* stars, one space between words."""
    return re.sub(r"\s+", " ", vo.replace("*", "")).strip()


def cues(data, max_chars=MAX_CHARS, max_lines=MAX_LINES):
    """[(start_ms, end_ms, [lines])] for every beat with a `vo`, in order and never overlapping."""
    out = []
    for b in data["beats"]:
        text = clean(b.get("vo") or "")
        if not text:
            continue
        lines = wrap(text, max_chars)
        groups = [lines[i:i + max_lines] for i in range(0, len(lines), max_lines)]
        a, z = round(b["start"] * 1000), round(b["end"] * 1000)
        weights = [sum(len(x) for x in g) for g in groups]
        total, acc, t0 = sum(weights), 0, a
        for g, w in zip(groups, weights):
            acc += w
            t1 = z if acc == total else a + round((z - a) * acc / total)
            if t1 > t0:
                out.append((t0, t1, g))
                t0 = t1
    for i in range(len(out) - 1):  # beats are back to back, but keep the guarantee explicit
        s, e, g = out[i]
        if e > out[i + 1][0]:
            out[i] = (s, out[i + 1][0], g)
    return [c for c in out if c[1] > c[0]]


def stamp(ms, sep):
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def srt(cs):
    return "\n".join(f"{i}\n{stamp(a, ',')} --> {stamp(z, ',')}\n" + "\n".join(g) + "\n"
                     for i, (a, z, g) in enumerate(cs, 1))


def vtt(cs):
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")  # noqa: E731
    return "WEBVTT\n\n" + "\n".join(f"{stamp(a, '.')} --> {stamp(z, '.')}\n" + "\n".join(map(esc, g)) + "\n"
                                    for a, z, g in cs)


def page_cues(data):
    """Cues for the burned-in layer: [[start_s, end_s, text]]."""
    return [[a / 1000, z / 1000, "\n".join(g)] for a, z, g in cues(data)]


CAPTION_JS = """(cues) => {
  // A caption bar over the page, updated after every render(t). Colours come from the template's
  // panel and ink variables, so it follows the page's theme.
  const css = document.createElement("style");
  css.textContent = `#vai-captions{position:fixed;left:0;right:0;margin:0 auto;width:fit-content;bottom:var(--cap-bottom,110px);
    z-index:2147483647;max-width:1600px;box-sizing:border-box;padding:14px 30px;border-radius:14px;text-align:center;white-space:pre-line;
    font-family:var(--cap-font,var(--sans,var(--mono,inherit)));font-size:var(--cap-size,44px);font-weight:600;line-height:1.25;letter-spacing:0;
    color:var(--cap-ink,var(--ink,#FFFFFF));
    background:var(--cap-bg,var(--panel,var(--surf,var(--surface,rgba(10,12,16,.88)))));
    box-shadow:0 6px 24px rgba(0,0,0,.25)}
    @media (orientation:portrait){#vai-captions{bottom:var(--cap-bottom,440px);max-width:800px;font-size:var(--cap-size,34px)}}`;
  document.head.appendChild(css);
  const bar = document.createElement("div");
  bar.id = "vai-captions";
  document.body.appendChild(bar);
  const draw = window.render;
  window.render = function (t) {
    const r = draw.apply(this, arguments);
    const c = cues.find(c => t >= c[0] && t < c[1]);
    bar.textContent = c ? c[2] : "";
    bar.style.display = c ? "block" : "none";
    return r;
  };
}"""


def main(argv):
    ap = argparse.ArgumentParser(prog="render.py subs", description="Write .srt and .vtt subtitles from beats.json.")
    ap.add_argument("beats", nargs="?", default="beats.json", help="beats.json (default: ./beats.json)")
    ap.add_argument("--max-chars", type=int, default=MAX_CHARS, help=f"characters per line (default {MAX_CHARS})")
    ap.add_argument("--out", help="output path without extension (default: subs next to beats.json)")
    a = ap.parse_args(argv)
    if a.max_chars < 10:
        raise SystemExit("--max-chars must be at least 10")
    import beats

    src = Path(a.beats)
    try:
        data = beats.load(src)
    except beats.BeatsError as e:
        raise SystemExit(str(e)) from None
    cs = cues(data, a.max_chars)
    if not cs:
        raise SystemExit(f"{src}: no beat has a 'vo' line, so there is nothing to subtitle")
    base = Path(a.out) if a.out else src.resolve().parent / "subs"
    for ext, fn in ((".srt", srt), (".vtt", vtt)):
        p = base.with_name(base.name + ext)
        p.write_text(fn(cs), encoding="utf-8")
        print("ok", p, f"({len(cs)} cues)")
    return 0
