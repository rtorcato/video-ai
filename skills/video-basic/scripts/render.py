"""Film an HTML video page frame by frame with headless Chrome and encode it with ffmpeg.

  python3 render.py [--size WxH] [--fps N] stills <page.html> <t> [<t> ...]       -> stills/still_<t>.jpg next to the page
  python3 render.py [--size WxH] [--fps N] video  <page.html> <out.mp4> [seconds] -> H.264 MP4 (default 1920x1080 @ 30)
  python3 render.py validate <beats.json> [...]                                     -> check beats.json files, change nothing

Pages are designed on a 1920x1080 stage. --size scales that stage to the output (3840x2160 = 2x, exact).
A size that is not 16:9 keeps the stage scale and pads the rest; vertical layouts need their own template.

The page must expose a deterministic window.render(t) (t in seconds). If a beats.json sits next to
the page, it is checked first (see beats.py) and written to beats.js, which the page loads. The
duration comes from the command line, else the last beat's end, else window.DURATION in the page.

Needs: pip install playwright && playwright install chromium   (or set CHROME=/path/to/chrome), ffmpeg.
"""
import os, subprocess, sys
from pathlib import Path

import beats

FPS = 30
W, H = 1920, 1080
STAGE_W, STAGE_H = 1920, 1080


def parse_opts(argv):
    """Pull --size WxH / --fps N out of argv (before or after the mode); return the remaining args."""
    global FPS, W, H
    rest, i = [], 0
    while i < len(argv):
        a = argv[i]
        if a in ("--size", "--fps") and i + 1 < len(argv):
            v = argv[i + 1]
            i += 2
        elif a.startswith(("--size=", "--fps=")):
            a, v = a.split("=", 1)
            i += 1
        else:
            rest.append(a)
            i += 1
            continue
        try:
            if a == "--size":
                W, H = (int(x) for x in v.lower().split("x"))
            else:
                FPS = int(v)
        except ValueError:
            raise SystemExit(f"bad {a} value: {v!r} (use --size WxH, --fps N)")
        if min(W, H, FPS) < 1 or W % 2 or H % 2:
            raise SystemExit("--size must be positive even numbers (H.264 yuv420p) and --fps >= 1")
    return rest


def launch(p):
    chrome = os.environ.get("CHROME")
    if chrome:
        opts = {"executable_path": chrome}
    elif sys.platform == "darwin":
        opts = {"channel": "chrome"}  # uses the installed Google Chrome
    else:
        opts = {}
    return p.chromium.launch(args=["--force-color-profile=srgb"], **opts)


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


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "validate":
        sys.exit(beats.main(sys.argv[2:]))
    args = parse_opts(sys.argv[1:])
    if len(args) < 3 or args[0] not in ("stills", "video"):
        raise SystemExit(__doc__)
    mode, page_path = args[0], Path(args[1]).resolve()
    scale = min(W / STAGE_W, H / STAGE_H)
    cfg = load_beats(page_path)
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = launch(p)
        pg = b.new_page(viewport={"width": round(W / scale), "height": round(H / scale)}, device_scale_factor=scale)
        pg.goto(page_path.as_uri())
        pg.evaluate("document.fonts.ready.then(() => true)")  # web fonts (the style templates) before frame 0
        pg.wait_for_timeout(600)
        if mode == "stills":
            out_dir = page_path.parent / "stills"
            out_dir.mkdir(exist_ok=True)
            for t in args[2:]:
                pg.evaluate(f"render({float(t)})")
                pg.screenshot(path=str(out_dir / f"still_{t}.jpg"), type="jpeg", quality=92)
            print("stills in", out_dir)
        else:
            out = Path(args[2]).resolve()
            if len(args) > 3:
                dur = float(args[3])
            else:
                dur = beats.duration(cfg) if cfg else pg.evaluate("window.DURATION")
            if not dur:
                raise SystemExit("Give the duration in seconds, or set window.DURATION in the page.")
            tmp = out.with_name(out.stem + ".part.mp4")
            ff = subprocess.Popen(
                ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(FPS), "-i", "-",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                 "-movflags", "+faststart", str(tmp)],
                stdin=subprocess.PIPE)
            n = int(round(dur * FPS))
            for i in range(n):
                pg.evaluate(f"render({i / FPS:.6f})")
                ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
            ff.stdin.close()
            if ff.wait() != 0:
                raise SystemExit("ffmpeg failed")
            os.replace(tmp, out)
            print("ok", out, n, "frames")
        b.close()


if __name__ == "__main__":
    main()
