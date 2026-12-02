"""Render the layers of a layered video page (index.html + beats.json in this folder).

  python3 render.py [--size WxH] [--fps N] stills <layer> <t> [<t> ...]   -> stills/<layer>_<t>.png
  python3 render.py [--size WxH] [--fps N] all                            -> every clip the timeline needs, into ../media/
  python3 render.py validate                                             -> check beats.json (every command does this first)
  python3 render.py sheet [<t> ...] [-o out.jpg]   -> contact sheet of the preview layer (default: mid-beat of every beat)
  python3 render.py check [<t> ...]                -> JSON pass/fail per frame of the preview layer, exit 1 on failure

Layers: preview (everything composited), cam (A-roll placeholder), gfx (graphics), cap (caption pills).
A size taller than wide (--size 1080x1920, for Shorts, Reels and TikTok) lays the page out on a 1080x1920 stage:
pipL, pipR and stack beats all draw the camera in the stack window on top, graphics underneath.
Transparent layers are written as PNG sequences (Resolve ignores alpha in ffmpeg-made ProRes 4444).
"""
import os, subprocess, sys
from pathlib import Path

import beats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check as checks

HERE = Path(__file__).resolve().parent
HORIZONTAL_STAGE, VERTICAL_STAGE = (1920, 1080), (1080, 1920)  # the page is laid out on one of these

WINDOW_MODES = ("pipL", "pipR", "stack")  # beats whose graphics layer has a hole for the camera: a PNG sequence with alpha


def stage():
    """The stage the page lays out on: 1080x1920 for an output taller than wide (9:16), else 1920x1080."""
    return VERTICAL_STAGE if H > W else HORIZONTAL_STAGE


def parse_opts(argv):
    """Pull --size WxH / --fps N out of argv; they override beats.json width/height/fps."""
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


MEDIA = HERE.parent / "media"


def load_cfg():
    try:
        return beats.load_pro(HERE / "beats.json")
    except beats.BeatsError as e:
        raise SystemExit(str(e)) from None


CFG = load_cfg()
FPS = CFG["fps"]
W, H = CFG.get("width", 1920), CFG.get("height", 1080)


def slug(b):
    return f'{b["id"]}-' + "".join(ch if ch.isalnum() else "-" for ch in b["name"].lower()).strip("-").replace("--", "-")


def write_cfg():
    CFG["fps"], CFG["width"], CFG["height"] = FPS, W, H
    beats.write_js(CFG, HERE)


def render_mp4(pg, layer, start, end, out, audio=False):
    tmp = out[:-4] + ".part.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(FPS), "-i", "-"]
    if audio:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest", "-c:a", "aac", "-b:a", "128k"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp]
    pg.evaluate(f"window.LAYER='{layer}'")
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(round((end - start) * FPS))
    for i in range(n):
        pg.evaluate(f"render({start + i / FPS:.6f})")
        ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit("ffmpeg failed: " + out)
    os.replace(tmp, out)
    print("ok", out, n)


def render_pngseq(pg, layer, start, end, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    pg.evaluate(f"window.LAYER='{layer}'")
    n = int(round((end - start) * FPS))
    for i in range(n):
        pg.evaluate(f"render({start + i / FPS:.6f})")
        pg.screenshot(path=str(folder / f"{folder.name}_{i + 1:04d}.png"), omit_background=True)
    print("ok", folder, n)


def main():
    args = parse_opts(sys.argv[1:])
    if args and args[0] == "validate":
        print(f"ok {HERE / 'beats.json'} ({len(CFG['beats'])} beats, {beats.duration(CFG):g}s)")
        return
    if not args or args[0] not in ("stills", "all", "sheet", "check"):
        raise SystemExit(__doc__)
    write_cfg()
    mode = args[0]
    STAGE_W, STAGE_H = stage()
    scale = min(W / STAGE_W, H / STAGE_H)
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        chrome = os.environ.get("CHROME", "/usr/bin/google-chrome")
        opts = {"executable_path": chrome} if os.path.exists(chrome) else ({"channel": "chrome"} if sys.platform == "darwin" else {})
        b = p.chromium.launch(args=["--force-color-profile=srgb"], **opts)
        pg = b.new_page(viewport={"width": round(W / scale), "height": round(H / scale)}, device_scale_factor=scale)
        pg.goto((HERE / "index.html").as_uri())
        pg.wait_for_timeout(800)
        if mode in ("sheet", "check"):
            args = args[1:]
            out = HERE / "stills" / "sheet.jpg"
            if "-o" in args:
                i = args.index("-o")
                if i + 1 >= len(args):
                    raise SystemExit("-o needs a file path")
                out, args = Path(args[i + 1]).resolve(), args[:i] + args[i + 2:]
            times = [float(t) for t in args] or [round((bt["start"] + bt["end"]) / 2, 2) for bt in CFG["beats"]]
            pg.evaluate("window.LAYER='preview'")
            if mode == "sheet":
                checks.sheet(pg, times, out, b)
            else:
                checks.check(pg, times, str(HERE / "index.html"))
        elif mode == "stills":
            layer = args[1]
            (HERE / "stills").mkdir(exist_ok=True)
            pg.evaluate(f"window.LAYER='{layer}'")
            for t in args[2:]:
                pg.evaluate(f"render({t})")
                pg.screenshot(path=str(HERE / "stills" / f"{layer}_{t}.png"), omit_background=True)
        elif mode == "all":
            total = beats.duration(CFG)
            for sub in ("camera", "graphics", "captions", "preview"):
                (MEDIA / sub).mkdir(parents=True, exist_ok=True)
            render_mp4(pg, "cam", 0, total, str(MEDIA / "camera" / "a-roll-placeholder.mp4"), audio=True)
            for bt in CFG["beats"]:
                if bt["mode"] == "cam":
                    continue
                if bt["mode"] in WINDOW_MODES:
                    render_pngseq(pg, "gfx", bt["start"], bt["end"], MEDIA / "graphics" / slug(bt))
                else:
                    render_mp4(pg, "gfx", bt["start"], bt["end"], str(MEDIA / "graphics" / (slug(bt) + ".mp4")))
            for c in CFG["captions"]:
                render_pngseq(pg, "cap", c["start"], c["end"], MEDIA / "captions" / c["id"])
            render_mp4(pg, "preview", 0, total, str(MEDIA / "preview" / "preview-flattened.mp4"))
        b.close()


if __name__ == "__main__":
    main()
