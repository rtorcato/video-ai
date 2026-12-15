"""Build the DaVinci Resolve / Final Cut timeline (FCPXML 1.9) from beats.json.

  python3 make_fcpxml.py [--size WxH] [--fps N] [--capcut] [/absolute/path/to/package]   (package defaults to the folder above this script)

--size / --fps override beats.json (use the same values you gave render.py) and pick the matching sequence format.
--capcut writes <project>-<kind>-capcut.fcpxml for CapCut instead. CapCut imports a PNG sequence as a single
  still (its first frame), so this mode first turns every PNG sequence into a PNG-in-MOV with alpha next to
  it (media/graphics/<beat>.mov, media/captions/<id>.mov; skipped when the .mov is newer than the frames) and
  points the timeline at those. Run it on the machine that has the package's media.

Tracks (Resolve names them V1, V2, V3 on import):
  V1  A-roll: one camera clip, cut at every beat. Window beats carry position + scale so the
      camera lands inside the rounded window. Audio of this clip is your voice track.
  V2  Graphics: one clip per beat (PNG sequence with alpha for window beats, H.264 for full-screen).
  V3  Captions: caption pills, PNG sequences with alpha.
Markers on V1 carry each beat's name and the line to say.
"""
import os, posixpath, subprocess, sys
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape, quoteattr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import beats  # noqa: E402  the shared beats.json validator (beats.py + beats.schema.json next to this file)

try:
    CFG = beats.load_pro(HERE / "beats.json")
except beats.BeatsError as e:
    raise SystemExit(str(e)) from None
W, H, FPS = CFG["width"], CFG["height"], CFG["fps"]
CAPCUT = "--capcut" in sys.argv[1:]
_args, _i = [], 1
while _i < len(sys.argv):
    _a = sys.argv[_i]
    if _a in ("--size", "--fps") and _i + 1 < len(sys.argv):
        _v, _i = sys.argv[_i + 1], _i + 2
    elif _a.startswith(("--size=", "--fps=")):
        _a, _v = _a.split("=", 1)
        _i += 1
    elif _a == "--capcut":
        _i += 1
        continue
    else:
        _args.append(_a)
        _i += 1
        continue
    try:
        if _a == "--size":
            W, H = (int(x) for x in _v.lower().split("x"))
        else:
            FPS = int(_v)
    except ValueError:
        raise SystemExit(f"bad {_a} value: {_v!r} (use --size WxH, --fps N)")
    if min(W, H, FPS) < 1:
        raise SystemExit("--size and --fps must be positive")
# the page is laid out on 1920x1080, or on 1080x1920 for an output taller than wide; beats.json window
# coordinates are in those pixels (render.py picks the stage the same way)
STAGE_W, STAGE_H = (1080, 1920) if H > W else (1920, 1080)
WINDOW_MODES = ("pipL", "pipR", "stack")
STACK_DEFAULT = {"x": 48, "y": 235, "w": 984, "h": 600, "r": 44}  # the vertical camera window when beats.json has no window.stack
# normpath, not resolve(): the package path is where it lives on the editing machine, which may not exist here.
# Run from source/ with ".." and the timeline would otherwise carry paths like source/../media/...
ROOT = Path(posixpath.normpath(Path(_args[0]).absolute().as_posix())) if _args else HERE.parent
LOCAL = HERE.parent  # the package on this machine, where --capcut renders its .mov files
KIND = CFG.get("kind", "explainer")  # used in the timeline and file names


def format_name():
    """FCPXML names the standard formats; custom sizes get no name and just carry width/height."""
    if (W, H) in ((1920, 1080), (1280, 720)):
        return f"FFVideoFormat{H}p{FPS}"
    if (W, H) == (3840, 2160):
        return f"FFVideoFormat3840x2160p{FPS}"
    return None


def tm(seconds):
    """Seconds -> FCPXML rational time on the FPS frame grid."""
    frames = round(seconds * FPS)
    return f"{frames * 100}/{FPS * 100}s" if frames else "0s"


def url(rel):
    return "file://" + quote(str((ROOT / rel).as_posix()))


def seq_to_mov(rel_dir, name):
    """Turn the PNG sequence in <package>/<rel_dir>/<name>/ into <package>/<rel_dir>/<name>.mov
    for CapCut, and return the .mov's package-relative path. The codec is PNG in a QuickTime .mov: CapCut keeps
    its alpha, while it shows ffmpeg-made ProRes 4444 alpha as solid black (tested with CapCut 9.9 on macOS)."""
    frames = LOCAL / rel_dir / name
    mov = LOCAL / rel_dir / f"{name}.mov"
    pngs = sorted(frames.glob(f"{name}_*.png"))
    if not pngs:
        raise SystemExit(f"--capcut: no PNG frames in {frames}")
    if not mov.exists() or mov.stat().st_mtime < max(f.stat().st_mtime for f in pngs):
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frames / f"{name}_%04d.png"),
               "-c:v", "png", "-pix_fmt", "rgba", str(mov)]
        try:
            subprocess.run(cmd, check=True)
        except (OSError, subprocess.CalledProcessError) as e:
            raise SystemExit(f"--capcut: ffmpeg failed on {frames}: {e}")
        print("rendered", mov)
    return f"{rel_dir}/{name}.mov"


def slug(b):
    return f'{b["id"]}-' + "".join(ch if ch.isalnum() else "-" for ch in b["name"].lower()).strip("-").replace("--", "-")


total = CFG["beats"][-1]["end"]
assets, spine = [], []

assets.append(f'<asset id="cam" name="a-roll-placeholder" start="0s" duration="{tm(total)}" hasVideo="1" hasAudio="1" '
              f'format="r1" audioSources="1" audioChannels="2" audioRate="48000">'
              f'<media-rep kind="original-media" src={quoteattr(url("media/camera/a-roll-placeholder.mp4"))}/></asset>')

for b in CFG["beats"]:
    if b["mode"] != "cam":
        # Transparent layers are PNG sequences: Resolve ignores alpha in ffmpeg-made ProRes 4444,
        # but reads it from PNG frames. Pointing at frame 0001 makes Resolve pick up the whole sequence.
        if b["mode"] not in WINDOW_MODES:
            rel = f"media/graphics/{slug(b)}.mp4"
        elif CAPCUT:
            rel = seq_to_mov("media/graphics", slug(b))
        else:
            rel = f"media/graphics/{slug(b)}/{slug(b)}_0001.png"
        assets.append(f'<asset id="g_{b["id"]}" name="{slug(b)}" start="0s" duration="{tm(b["end"] - b["start"])}" '
                      f'hasVideo="1" format="r1"><media-rep kind="original-media" '
                      f'src={quoteattr(url(rel))}/></asset>')
for c in CFG["captions"]:
    assets.append(f'<asset id="{c["id"]}" name="caption-{c["id"]}" start="0s" duration="{tm(c["end"] - c["start"])}" '
                  f'hasVideo="1" format="r1"><media-rep kind="original-media" '
                  f'src={quoteattr(url(seq_to_mov("media/captions", c["id"]) if CAPCUT else "media/captions/" + c["id"] + "/" + c["id"] + "_0001.png"))}/></asset>')

for b in CFG["beats"]:
    s, e = b["start"], b["end"]
    inner = []
    if b["mode"] in WINDOW_MODES:
        # on a vertical stage pipL, pipR and stack all draw the camera in the one stack window
        if H > W:
            w = CFG["window"].get("stack", STACK_DEFAULT)
            k = max(CFG["window"]["cameraScale"], w["w"] / STAGE_W + 0.01)
        else:
            w = CFG["window"]["right" if b["mode"] == "pipR" else "left"]
            k = CFG["window"]["cameraScale"]
        # FCPXML position is in percent of frame height, origin at centre, +y up.
        # Window coordinates are stage pixels, and percent-of-height is the same at any uniform scale.
        px = ((w["x"] + w["w"] / 2) - STAGE_W / 2) / STAGE_H * 100
        py = -((w["y"] + w["h"] / 2) - STAGE_H / 2) / STAGE_H * 100 + 0.0
        py = 0.0 if abs(py) < 1e-9 else py
        inner.append(f'<adjust-transform position="{px:.4f} {py:.4f}" scale="{k} {k}"/>')
    # connected clips: offset is in the parent clip's own time (its start = s)
    if b["mode"] != "cam":
        inner.append(f'<asset-clip ref="g_{b["id"]}" lane="1" offset="{tm(s)}" name="{slug(b)}" start="0s" '
                     f'duration="{tm(e - s)}" format="r1" tcFormat="NDF"/>')
    for c in CFG["captions"]:
        if s <= c["start"] < e:
            inner.append(f'<asset-clip ref="{c["id"]}" lane="2" offset="{tm(c["start"])}" name="caption: {escape(c["text"])}" '
                         f'start="0s" duration="{tm(c["end"] - c["start"])}" format="r1" tcFormat="NDF"/>')
    inner.append(f'<marker start="{tm(s)}" duration="{tm(1 / FPS)}" value={quoteattr(b["id"] + " · " + b["name"])} '
                 f'note={quoteattr("SAY: " + b["vo"])}/>')
    spine.append(f'<asset-clip ref="cam" offset="{tm(s)}" name="A-roll · {escape(b["name"])}" start="{tm(s)}" '
                 f'duration="{tm(e - s)}" format="r1" tcFormat="NDF" audioRole="dialogue">' + "".join(inner) + '</asset-clip>')

FMT_NAME = f' name="{format_name()}"' if format_name() else ""
xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE fcpxml>
<fcpxml version="1.9">
  <resources>
    <format id="r1"{FMT_NAME} frameDuration="100/{FPS * 100}s" width="{W}" height="{H}" colorSpace="1-1-1 (Rec. 709)"/>
    {chr(10).join("    " + a for a in assets).strip()}
  </resources>
  <library>
    <event name="{CFG["project"]} {KIND}">
      <project name="{CFG["project"]} {KIND}">
        <sequence format="r1" duration="{tm(total)}" tcStart="0s" tcFormat="NDF" audioLayout="stereo" audioRate="48k">
          <spine>
            {chr(10).join("            " + c for c in spine).strip()}
          </spine>
        </sequence>
      </project>
    </event>
  </library>
</fcpxml>
'''
# The timeline goes into the package path when it exists on this machine, else into the local package.
OUT_DIR = ROOT if ROOT.is_dir() else LOCAL
out = Path(os.environ.get("FCPXML_OUT", str(OUT_DIR / f'{CFG["project"]}-{KIND}{"-capcut" if CAPCUT else ""}.fcpxml')))
out.write_text(xml)
print("wrote", out)
