"""Film an HTML video page frame by frame with headless Chrome and encode it with ffmpeg.

  python3 render.py [--size WxH] [--fps N] stills <page.html> <t> [<t> ...]       -> stills/still_<t>.jpg next to the page
  python3 render.py [--size WxH] [--fps N] video  <page.html> <out.mp4> [seconds] -> H.264 MP4 (default 1920x1080 @ 30)
  python3 render.py sheet <page.html> [<t> ...] [-o out.jpg]  -> contact sheet (default: 8 frames, stills/sheet.jpg)
  python3 render.py check <page.html> [<t> ...]               -> JSON pass/fail per frame, exit 1 on failure
  python3 render.py validate <beats.json> [...]                                     -> check beats.json files, change nothing
  python3 render.py compose <page.html> <render.mp4> <take.mp4> <out.mp4> [--offset S] [--box SEL]
                                                       -> the recorded take in the page's camera box, with its audio
  python3 render.py grade apply <in.mp4> <out.mp4> [--beats beats.json] [--look NAME] [--lut F.cube] ...
  python3 render.py grade check <graded.mp4> [--against <original.mp4>]   -> colour grade with a LUT, a look or corrections; see grade.py
  python3 render.py kit <page.html> [out_dir]   -> publish kit: thumb.jpg, PUBLISH.md, loop.gif, loop.webm
                                                   (thumb, publish and loop make one each; see publish.py)
  python3 render.py subs [beats.json] [--max-chars N] [--out BASE]                  -> BASE.srt + BASE.vtt from the vo lines
  python3 render.py clips check|trim <clips.json> [...]                              -> check clips.json, cut its clips; see clips.py
  python3 render.py review <page.html> [--video RATIO=PATH] [--no-check] [--open]   -> review.html: preview, checks, timeline, copy-back instruction

Video options: --jobs N films N segments at once (default: half the CPUs, at most 4). An interrupted
render resumes where it stopped; --fresh starts over. --offline (any mode) fails the render if the page
tries to load anything from the network. --captions (stills or video) burns the beats' vo lines in as
captions, the same cues `subs` writes (see subs.py); it needs a beats.json.

A clips.json next to the page is checked before a video renders: a clip with licence "unknown" stops the
render, and so does CC-BY-SA-* unless you pass --allow-sharealike (see clips.py).

Pages are designed on a 1920x1080 stage. --size scales that stage to the output (3840x2160 = 2x, exact).
A vertical size (taller than wide, e.g. --size 1080x1920 for Shorts, Reels and TikTok) uses a 1080x1920
stage instead when the page has a vertical layout (every shipped template does; see parallel.stage_for).
Any other size keeps the stage scale and pads the rest.

The page must expose a deterministic window.render(t) (t in seconds). If a beats.json sits next to
the page, it is checked first (see beats.py) and written to beats.js, which the page loads. The
duration comes from the command line, else the last beat's end, else window.DURATION in the page.

compose finds the camera box (`.cam`, or --box SEL) in every frame of the page and lays the take into
it with the box's rounded corners, following the box as it moves; see compose.py.

Needs: pip install playwright && playwright install chromium   (or set CHROME=/path/to/chrome), ffmpeg.
"""
import os, shutil, sys
from pathlib import Path

import beats
import publish
import check as checks
from parallel import open_page, launch, render_video, stage_for

HERE = Path(__file__).resolve().parent

FPS = 30
W, H = 1920, 1080
JOBS = max(1, min(4, (os.cpu_count() or 2) // 2))
FLAGS = set()  # --offline, --fresh, --captions, --allow-sharealike


def parse_opts(argv):
    """Pull the options out of argv (before or after the mode); return the remaining args."""
    global FPS, W, H, JOBS
    rest, i = [], 0
    while i < len(argv):
        a = argv[i]
        if a in ("--offline", "--fresh", "--captions", "--allow-sharealike"):
            FLAGS.add(a)
            i += 1
            continue
        if a in ("--size", "--fps", "--jobs") and i + 1 < len(argv):
            v = argv[i + 1]
            i += 2
        elif a.startswith(("--size=", "--fps=", "--jobs=")):
            a, v = a.split("=", 1)
            i += 1
        else:
            rest.append(a)
            i += 1
            continue
        try:
            if a == "--size":
                W, H = (int(x) for x in v.lower().split("x"))
            elif a == "--jobs":
                JOBS = int(v)
            else:
                FPS = int(v)
        except ValueError:
            raise SystemExit(f"bad {a} value: {v!r} (use --size WxH, --fps N, --jobs N)")
        if JOBS < 1:
            raise SystemExit("--jobs must be >= 1")
        if min(W, H, FPS) < 1 or W % 2 or H % 2:
            raise SystemExit("--size must be positive even numbers (H.264 yuv420p) and --fps >= 1")
    return rest


def ensure_fonts(page_path):
    """Copy the vendored fonts/ (see scripts/vendor_fonts.py) next to a page that links fonts/fonts.css, and
    overlays.js, overlay_styles.js and the overlay_style_*.js themes next to a page that loads them."""
    text = page_path.read_text(encoding="utf-8", errors="replace")
    if HERE != page_path.parent.resolve():
        for name in ("overlays.js", "overlay_styles.js", *sorted(p.name for p in HERE.glob("overlay_style_*.js"))):
            if name in text and (HERE / name).is_file():
                shutil.copyfile(HERE / name, page_path.parent / name)
    src, dest = HERE / "fonts", page_path.parent / "fonts"
    if "fonts/fonts.css" not in text:
        return
    if src.is_dir() and src.resolve() != dest.resolve():
        shutil.copytree(src, dest, dirs_exist_ok=True)
    if not (dest / "fonts.css").is_file():
        raise SystemExit(f"{page_path.name} links fonts/fonts.css, but there is no fonts/ folder next to it or to "
                         "render.py. Copy the skill's scripts/fonts/ folder next to the page.")


def load_beats(page_path):
    """Check the page's beats.json (if any) and write beats.js beside it. Returns the beats or None."""
    src = page_path.parent / "beats.json"
    if not src.is_file():
        return None
    try:
        data = beats.load(src)
    except beats.BeatsError as e:
        raise SystemExit(str(e)) from None
    beats.write_js(data, page_path.parent)
    return data


def gate_clips(page_path):
    """Refuse to render when the clips.json next to the page has a clip we may not use. Prints warnings."""
    src = page_path.parent / "clips.json"
    if not src.is_file():
        return
    import clips
    try:
        data = clips.load(src)
    except clips.ClipsError as e:
        raise SystemExit(str(e)) from None
    problems, warnings = clips.check(data, src.parent, "--allow-sharealike" in FLAGS)
    for w in warnings:
        print("warning:", w, file=sys.stderr)
    if problems:
        raise SystemExit(str(clips.ClipsError(src, problems)))


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "validate":
        sys.exit(beats.main(sys.argv[2:]))
    if len(sys.argv) >= 2 and sys.argv[1] == "subs":
        import subs
        sys.exit(subs.main(sys.argv[2:]))
    if len(sys.argv) >= 3 and sys.argv[1] == "clips":
        import clips
        sys.exit(clips.main(sys.argv[2:]))
    if len(sys.argv) >= 2 and sys.argv[1] == "review":
        import review
        sys.exit(review.main(sys.argv[2:]))
    args = parse_opts(sys.argv[1:])
    if args and args[0] == "compose":
        import compose
        compose.main(args[1:], "--offline" in FLAGS)
        return
    if args and args[0] == "grade":
        import grade
        grade.main(args[1:])
        return
    if args and args[0] in publish.MODES:
        return publish.main(args, lambda pg: (ensure_fonts(pg), load_beats(pg))[1], "--offline" in FLAGS)
    if len(args) < 2 or args[0] not in ("stills", "video", "sheet", "check") or (args[0] in ("stills", "video") and len(args) < 3):
        raise SystemExit(__doc__)
    mode, page_path = args[0], Path(args[1]).resolve()
    stage_w, stage_h = stage_for(page_path, W, H)
    scale = min(W / stage_w, H / stage_h)
    cfg = load_beats(page_path)
    if mode == "video":
        gate_clips(page_path)
    from playwright.sync_api import sync_playwright

    ensure_fonts(page_path)
    offline = "--offline" in FLAGS
    captions = None
    if "--captions" in FLAGS:
        if not cfg:
            raise SystemExit("--captions needs a beats.json next to the page: the captions are its vo lines")
        import subs
        captions = subs.page_cues(cfg) or None
        if not captions:
            print("warning: --captions, but no beat has a vo line; rendering without captions")
    if mode == "video":
        out = Path(args[2]).resolve()
        dur = float(args[3]) if len(args) > 3 else (beats.duration(cfg) if cfg else None)
        if dur is None:  # no beats.json: ask the page
            with sync_playwright() as p:
                b = launch(p)
                dur = open_page(b, page_path, W, H, scale, offline).evaluate("window.DURATION")
                b.close()
        if not dur:
            raise SystemExit("Give the duration in seconds, or set window.DURATION in the page.")
        n = render_video(page_path, out, dur, FPS, W, H, scale, JOBS, offline, "--fresh" in FLAGS, captions)
        print("ok", out, n, "frames")
        return
    if mode in ("sheet", "check"):
        rest = args[2:]
        out = page_path.parent / "stills" / "sheet.jpg"
        if "-o" in rest:
            i = rest.index("-o")
            if i + 1 >= len(rest):
                raise SystemExit("-o needs a file path")
            out, rest = Path(rest[i + 1]).resolve(), rest[:i] + rest[i + 2:]
        with sync_playwright() as p:
            b = launch(p)
            pg = open_page(b, page_path, W, H, scale, offline, beats.duration(cfg) if cfg else 0)
            times = checks.sample_times(pg, rest)
            if mode == "sheet":
                checks.sheet(pg, times, out, b)
            else:
                checks.check(pg, times, str(page_path))
            b.close()
        return
    with sync_playwright() as p:
        b = launch(p)
        warm = beats.duration(cfg) if cfg else max(float(t) for t in args[2:])
        pg = open_page(b, page_path, W, H, scale, offline, warm, captions)
        out_dir = page_path.parent / "stills"
        out_dir.mkdir(exist_ok=True)
        for t in args[2:]:
            pg.evaluate(f"render({float(t)})")
            pg.screenshot(path=str(out_dir / f"still_{t}.jpg"), type="jpeg", quality=92)
        print("stills in", out_dir)
        b.close()


if __name__ == "__main__":
    main()
