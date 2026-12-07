"""A local review page for one video: what the agent made, what the checks said, and a way to send precise changes back.

  python3 render.py review <page.html> [--out review.html] [--video 16:9=a.mp4 --video 9:16=b.mp4] [--no-check] [--open]

Writes one self-contained HTML file (default: review.html next to the page) and prints its path. It shows
the input files and every pipeline step with its check result, the rendered video and a frame per beat
(with a safe-area overlay at 16:9 and 9:16), and the beats, voice-over lines, captions and checks on one
timeline. Click a beat or a caption, type what should change, and the page builds one instruction (which
beats.json to edit, which items, and the commands that re-render and re-check both sizes) with a button
that copies it. Paste it back into the agent's chat.

The page is offline: fonts and data are inlined, nothing is fetched, and it opens from file://. The videos
stay where they are and are linked by relative path; without them the page shows the frame grabs.

Without --no-check this runs `render.py check` at 1920x1080 and at 1080x1920 (the checks take a minute).
Videos are found next to the page and in out/ (a name with 9x16 or vertical is the 9:16 render), or named
with --video RATIO=PATH.

Needs Playwright and Chrome, like render.py.
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import webbrowser
from pathlib import Path

import beats
import subs
from parallel import HORIZONTAL_STAGE, VERTICAL_STAGE, launch, open_page, stage_for

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "review_template.html"
SIZES = {"16:9": (1920, 1080), "9:16": (1080, 1920)}
THUMB_W = 480  # frame grabs are this wide at 16:9 (and this tall at 9:16)
RULES = ["text-overflow", "outside-canvas", "card-overlap", "contrast", "determinism"]
AUDIO = (".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg")
FONT_FILES = {  # (family, weight) -> file in fonts/, the latin subsets the page uses
    ("Archivo", "400 900"): "archivo/archivo-latin-4c98b9d490.woff2",
    ("IBM Plex Mono", "400"): "ibmplexmono/ibmplexmono-latin-52de700912.woff2",
    ("IBM Plex Mono", "500"): "ibmplexmono/ibmplexmono-latin-f17f51948d.woff2",
    ("IBM Plex Mono", "600"): "ibmplexmono/ibmplexmono-latin-5b7716398b.woff2",
}


def fonts_css():
    """@font-face rules with the fonts inlined as data: URLs, so the page needs no files next to it."""
    out = []
    for (family, weight), rel in FONT_FILES.items():
        f = HERE / "fonts" / rel
        if not f.is_file():
            continue
        b64 = base64.b64encode(f.read_bytes()).decode()
        out.append(f"@font-face{{font-family:'{family}';font-weight:{weight};font-style:normal;font-display:block;"
                   f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
    return "\n".join(out)


def rel(path, start):
    return os.path.relpath(Path(path).resolve(), Path(start).resolve())


def url(path, start):
    """A relative URL for <video src>, from the folder the review page lives in."""
    return "/".join(urllib.parse.quote(p) for p in Path(rel(path, start)).parts)


def find_videos(page, given):
    """{ratio: path} from --video flags, else the newest .mp4 next to the page and in out/."""
    found = {}
    for spec in given:
        ratio, _, p = spec.partition("=")
        if ratio not in SIZES or not p:
            raise SystemExit(f"--video wants RATIO=PATH with RATIO 16:9 or 9:16, got {spec!r}")
        if not Path(p).is_file():
            raise SystemExit(f"--video {spec}: {p} is not a file")
        found[ratio] = Path(p).resolve()
    if given:
        return found
    cands = [p for d in (page.parent, page.parent / "out") if d.is_dir() for p in d.glob("*.mp4") if ".tmp" not in p.name]
    for p in sorted(cands, key=lambda p: p.stat().st_mtime):
        found["9:16" if re.search(r"9x16|vertical|portrait", p.name, re.I) else "16:9"] = p
    return found


def run_check(page, ratio):
    """The `render.py check` report for one size: {"ran": bool, "times": [...], "frames": [...]}."""
    w, h = SIZES[ratio]
    res = subprocess.run([sys.executable, str(HERE / "render.py"), "--size", f"{w}x{h}", "check", str(page)],
                         capture_output=True, text=True)
    try:
        rep = json.loads(res.stdout)
    except ValueError:
        tail = (res.stderr or res.stdout).strip().splitlines()[-3:]
        return {"ran": False, "error": " | ".join(tail) or "check produced no report", "frames": []}
    return {"ran": True, "times": [f["t"] for f in rep["frames"]], "frames": rep["frames"]}


def grab_frames(page, cfg, ratio):
    """One small JPEG per beat (taken at the beat's middle) as data: URLs, at the given size."""
    from playwright.sync_api import sync_playwright

    stage_w, stage_h = stage_for(page, *SIZES[ratio])
    scale = THUMB_W / HORIZONTAL_STAGE[0]  # both sizes: 480x270 at 16:9, 270x480 at 9:16
    out = []
    with sync_playwright() as p:
        b = launch(p)
        pg = open_page(b, page, round(stage_w * scale), round(stage_h * scale), scale, False, beats.duration(cfg))
        for beat in cfg["beats"]:
            pg.evaluate(f"render({(beat['start'] + beat['end']) / 2:.4f})")
            shot = pg.screenshot(type="jpeg", quality=72)
            out.append("data:image/jpeg;base64," + base64.b64encode(shot).decode())
        b.close()
    return out


def label(beat):
    """(kicker, heading) for a beat, from whichever fields its template uses."""
    def first(*keys):
        for k in keys:
            v = beat.get(k)
            if isinstance(v, str) and v.strip():
                return v.replace("*", "").strip()
        return ""
    return first("kicker", "label", "eyebrow") or beat.get("type", ""), first("title", "text", "name", "heading", "bigword")


def build(page, args):
    page = page.resolve()
    out = Path(args.out).resolve() if args.out else page.parent / "review.html"
    if out == TEMPLATE.resolve():
        raise SystemExit(f"{out} is the page template; choose another --out")
    cwd = Path.cwd()
    bj = page.parent / "beats.json"
    if not bj.is_file():
        raise SystemExit(f"{page.parent}: no beats.json next to {page.name}; the review page is built from it")
    try:
        cfg = beats.load(bj)
    except beats.BeatsError as e:
        raise SystemExit(str(e)) from None
    dur = beats.duration(cfg)
    import render  # the page loads beats.js and fonts/ the way render.py sets them up

    beats.write_js(cfg, page.parent)
    render.ensure_fonts(page)
    videos = find_videos(page, args.video)
    cues = subs.cues(cfg)
    caps = []
    for i, (a, z, lines) in enumerate(cues):
        mid = a / 1000
        bi = next((j for j, b in enumerate(cfg["beats"]) if b["start"] <= mid < b["end"]), len(cfg["beats"]) - 1)
        caps.append({"s": a / 1000, "e": z / 1000, "t": " ".join(lines), "beat": bi})

    print("review: grabbing frames", file=sys.stderr)
    frames = {r: grab_frames(page, cfg, r) for r in SIZES}
    checks = {}
    if args.no_check:
        checks = {r: None for r in SIZES}
    else:
        for r in SIZES:
            print(f"review: checking {r}", file=sys.stderr)
            checks[r] = run_check(page, r)
    rules = {r: RULES + (["safe-zone"] if stage_for(page, *SIZES[r]) == VERTICAL_STAGE else []) for r in SIZES}

    ran = [c for c in checks.values() if c and c["ran"]]
    failed = any(f["issues"] for c in ran for f in c["frames"])
    audio = sorted(p.name for p in page.parent.iterdir() if p.suffix.lower() in AUDIO) if page.parent.is_dir() else []
    srt = (page.parent / "subs.srt").is_file() or (page.parent / "subs.vtt").is_file()
    published = any((page.parent / n).is_file() for n in ("PUBLISH.md", "thumb.jpg"))
    steps = [
        {"t": "validate", "c": "beats.py", "st": "pass", "n": f"{len(cfg['beats'])} beats"},
        {"t": "voice", "c": "video-voice", "st": "pass" if audio else "skip", "n": audio[0] if audio else ""},
        {"t": "render 16:9", "c": "render.py video", "st": "pass" if "16:9" in videos else "skip", "n": ""},
        {"t": "render 9:16", "c": "render.py --size 1080x1920 video", "st": "pass" if "9:16" in videos else "skip", "n": ""},
        {"t": "captions", "c": "subs.py → srt, vtt, burn-in", "st": "pass" if srt else "skip", "n": f"{len(caps)} cues" if srt else ""},
        {"t": "check", "c": "check.py · %d frames × 2 sizes" % (len(ran[0]["frames"]) if ran else 0), "key": "check",
         "st": ("fail" if failed else "pass") if ran else "skip", "n": ""},
        {"t": "publish", "c": "publish.py", "st": "pass" if published else "skip", "n": ""},
    ]
    errors = [f"{r}: {c['error']}" for r, c in checks.items() if c and not c["ran"]]
    if errors:
        steps[5]["st"], steps[5]["n"] = "fail", "no report"
        steps[5]["error"] = "; ".join(errors)
    for i, s in enumerate(steps, 1):
        s["id"] = i

    sources = [{"n": "beats.json", "s": f"{len(cfg['beats'])} beats · {dur:g} s" + (f" · {cfg['name']}" if cfg.get("name") else "")},
               {"n": page.name, "s": "the page · " + " and ".join("%dx%d" % stage_for(page, *SIZES[r]) for r in SIZES) + " stages"}]
    sources += [{"n": a, "s": "voice-over audio"} for a in audio]
    if (page.parent / "fonts").is_dir():
        sources.append({"n": "fonts/", "s": "bundled web fonts"})

    blob = {
        "project": rel(bj, cwd), "page": rel(page, cwd), "renderPy": rel(HERE / "render.py", cwd),
        "review": rel(out, cwd),
        "renders": {r: rel(videos[r], cwd) if r in videos else rel(page.parent / ("%s%s.mp4" % (page.stem, "-9x16" if r == "9:16" else "")), cwd)
                    for r in SIZES},
        "videos": {r: url(videos[r], out.parent) for r in videos},
        "sizes": {r: "%dx%d" % SIZES[r] for r in SIZES},
        "fps": 30, "dur": dur, "name": cfg.get("name", ""),
        "built": time.strftime("%Y-%m-%d %H:%M"),
        "sources": sources, "steps": steps,
        "beats": [dict(zip(("k", "h"), label(b)), id=b["id"], type=b.get("type", ""), s=b["start"], e=b["end"], vo=b.get("vo", ""))
                  for b in cfg["beats"]],
        "caps": caps, "frames": frames, "checks": checks, "rules": rules,
    }
    data = json.dumps(blob, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*@FONTS@*/", fonts_css()).replace("/*@DATA@*/null", data)
    out.write_text(html, encoding="utf-8")
    return out, failed


def main(argv):
    ap = argparse.ArgumentParser(prog="render.py review", description="Write a self-contained review page for a video.")
    ap.add_argument("page", help="the video's page.html (beats.json next to it)")
    ap.add_argument("--out", help="where to write the page (default: review.html next to the page)")
    ap.add_argument("--video", action="append", default=[], metavar="RATIO=PATH", help="a rendered MP4: 16:9=out/a.mp4 or 9:16=out/b.mp4")
    ap.add_argument("--no-check", action="store_true", help="skip the checks (the step shows as not run)")
    ap.add_argument("--open", action="store_true", help="open the page in the default browser")
    a = ap.parse_args(argv)
    page = Path(a.page)
    if not page.is_file():
        raise SystemExit(f"{page}: no such page")
    out, failed = build(page, a)
    print("review", out)
    if a.open:
        webbrowser.open(out.as_uri())
    return 0
