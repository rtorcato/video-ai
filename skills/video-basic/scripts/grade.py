"""Colour-grade a finished video with ffmpeg: a .cube LUT, a built-in look, and basic corrections.

  python3 grade.py apply <in.mp4> <out.mp4> [--beats beats.json] [grade options]  -> graded copy, audio untouched
  python3 grade.py check <graded.mp4> [--against <original.mp4>] [-n N]           -> clipped / crushed report

Grade options (a whole-clip grade; they override the "grade" in beats.json):
  --look NAME       neutral | warm | cool | high-contrast
  --lut FILE.cube   your own 3D LUT (ship only files you made or have the right to use; nothing is downloaded)
  --strength S      0..1, how much of the grade to mix in (default 1)
  --exposure EV     stops, -3..3
  --contrast C      multiplier, 0.5..2 (1 = unchanged)
  --saturation S    multiplier, 0..3 (1 = unchanged)
  --warmth W        white balance, -1 (cool) .. 1 (warm)

beats.json can carry the same fields as a `grade` object at the top (the whole video) and on any beat
(that beat only, replacing the top one). Relative LUT paths resolve from the beats.json folder.

`apply` filters the video with lut3d / lutrgb / eq / colorbalance, switched on and off by
time, then runs the check against the input and prints a warning for each frame where grading clipped
highlights or crushed blacks. `check` alone exits 1 when --against shows the grade made it worse by more
than LIMIT of the picture; without --against it only reports. Needs ffmpeg and ffprobe; stdlib only.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

LOOKS = {
    "neutral": {},
    "warm": {"warmth": 0.45, "saturation": 1.05},
    "cool": {"warmth": -0.45, "saturation": 1.03},
    "high-contrast": {"contrast": 1.25, "saturation": 1.1},
}
RANGES = {"exposure": (-3, 3), "contrast": (0.5, 2), "saturation": (0, 3), "warmth": (-1, 1), "strength": (0, 1)}
FIELDS = ("look", "lut", "strength", "exposure", "contrast", "saturation", "warmth")
LIMIT = 0.02   # grading may add this fraction of clipped or crushed pixels before check fails
HIGH, LOW = 250, 5  # full-range 8-bit luma at or beyond which a pixel counts as clipped / crushed


def parse_lut(path):
    """Fail early, in plain words, if the file is not a usable .cube; return it as a filtergraph-safe path."""
    p = Path(path)
    if re.match(r"^[a-z]+://", str(path)):
        raise SystemExit(f"{path}: LUTs are not downloaded; give a local .cube file")
    if p.suffix.lower() != ".cube" or not p.is_file():
        raise SystemExit(f"{path}: not a .cube file")
    if "'" in str(p):
        raise SystemExit(f"{path}: rename the LUT; quotes in the path break the ffmpeg filter")
    size = rows = 0
    for line in p.read_text(errors="replace").splitlines():
        line = line.strip()
        if line.startswith("LUT_3D_SIZE"):
            size = int(line.split()[1])
        elif line and not line.startswith(("#", "TITLE", "DOMAIN", "LUT_1D")) and len(line.split()) == 3:
            rows += 1
    if not size:
        raise SystemExit(f"{path}: no LUT_3D_SIZE line; only 3D .cube LUTs are supported")
    if rows != size ** 3:
        raise SystemExit(f"{path}: LUT_3D_SIZE {size} needs {size ** 3} rows, found {rows}")
    return str(p.resolve()).replace("\\", "/")


def resolve(grade, base):
    """Merge a look with the explicit fields; validate. Returns None when the grade does nothing."""
    if not grade:
        return None
    unknown = set(grade) - set(FIELDS)
    if unknown:
        raise SystemExit(f"grade: unknown field(s) {', '.join(sorted(unknown))}; known: {', '.join(FIELDS)}")
    look = grade.get("look", "neutral")
    if look not in LOOKS:
        raise SystemExit(f"grade: look {look!r} is not one of {', '.join(LOOKS)}")
    g = {**LOOKS[look], **{k: v for k, v in grade.items() if k not in ("look", "lut")}}
    for k, (lo, hi) in RANGES.items():
        if k in g and not (isinstance(g[k], (int, float)) and not isinstance(g[k], bool) and lo <= g[k] <= hi):
            raise SystemExit(f"grade: {k} must be a number from {lo} to {hi}, got {g[k]!r}")
    if grade.get("lut"):
        if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", str(grade["lut"])):
            raise SystemExit(f"{grade['lut']}: LUTs are not downloaded; give a local .cube file")
        lut = Path(grade["lut"])
        g["lut"] = parse_lut(lut if lut.is_absolute() else Path(base) / lut)
    g.setdefault("strength", 1)
    active = g.get("lut") or g.get("exposure", 0) != 0 or g.get("contrast", 1) != 1 or g.get("saturation", 1) != 1 or g.get("warmth", 0) != 0
    return g if active and g["strength"] > 0 else None


def stage_filters(g, enable=""):
    """The filter chain for one grade; `enable` is appended to each filter so it switches by time."""
    f = []
    if g.get("lut"):
        f.append(f"lut3d=file='{g['lut']}':interp=tetrahedral{enable}")
    if g.get("exposure"):
        m = 2 ** g["exposure"]
        f.append(f"lutrgb=r='clip(val*{m:.4f},0,maxval)':g='clip(val*{m:.4f},0,maxval)':b='clip(val*{m:.4f},0,maxval)'{enable}")
    if g.get("contrast", 1) != 1 or g.get("saturation", 1) != 1:
        f.append(f"eq=contrast={g.get('contrast', 1)}:saturation={g.get('saturation', 1)}{enable}")
    if g.get("warmth"):
        w = g["warmth"] * 0.25
        f.append(f"colorbalance=rs={w:.4f}:rm={w:.4f}:rh={w:.4f}:bs={-w:.4f}:bm={-w:.4f}:bh={-w:.4f}{enable}")
    return f


def segments(cfg, base, total):
    """[(start, end, grade)] over the whole video: a beat's own grade, else the top-level one; neutral stretches dropped."""
    top = resolve((cfg or {}).get("grade"), base)
    beats = (cfg or {}).get("beats") or []
    if not beats:
        return [(0, total, top)] if top else []
    out = []
    for b in beats:
        g = resolve(b["grade"], base) if "grade" in b else top
        if not g:
            continue
        if out and out[-1][2] == g and abs(out[-1][1] - b["start"]) < 1e-6:
            out[-1] = (out[-1][0], b["end"], g)
        else:
            out.append((b["start"], b["end"], g))
    return out


def graph(segs, whole_length):
    """The -filter_complex string. A full-strength grade over the whole video is a plain chain."""
    parts, cur = [], "0:v"
    for i, (s, e, g) in enumerate(segs):
        span = "" if whole_length and len(segs) == 1 else f":enable='gte(t,{s})*lt(t,{e})'"
        if g["strength"] >= 1:
            chain = stage_filters(g, span)
            parts.append(f"[{cur}]{','.join(chain)}[v{i}]")
        else:
            k = g["strength"]
            chain = stage_filters(g)
            parts.append(f"[{cur}]split[a{i}][b{i}]")
            parts.append(f"[b{i}]{','.join(chain)}[g{i}]")
            parts.append(f"[a{i}][g{i}]blend=all_expr='A*(1-{k})+B*{k}'{span}[v{i}]")
        cur = f"v{i}"
    return ";".join(parts), cur


def probe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise SystemExit(f"{path}: ffprobe could not read the duration")


def frame_stats(path, t):
    """(clipped, crushed) fractions of the frame at t seconds, from a small full-range grey copy."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1",
                        "-vf", "scale=160:-2:out_range=full,format=gray", "-f", "rawvideo", "-"], capture_output=True)
    px = r.stdout
    if not px:
        return None
    return sum(1 for v in px if v >= HIGH) / len(px), sum(1 for v in px if v <= LOW) / len(px)


def check(graded, original=None, n=8):
    """Sample n frames; return (ok, rows). With an original, a row fails when grading added more than LIMIT."""
    dur = probe_duration(graded)
    rows, ok = [], True
    for i in range(n):
        t = round((i + 0.5) * dur / n, 2)
        a = frame_stats(graded, t)
        if a is None:
            continue
        row = {"t": t, "clipped": round(a[0], 4), "crushed": round(a[1], 4), "issues": []}
        if original:
            b = frame_stats(original, t)
            if b:
                for name, now, was in (("clipped highlights", a[0], b[0]), ("crushed blacks", a[1], b[1])):
                    if now - was > LIMIT:
                        row["issues"].append(f"{name}: {was:.1%} -> {now:.1%} of the frame")
        ok = ok and not row["issues"]
        rows.append(row)
    return ok, rows


def build_grade(args):
    g = {k: getattr(args, k) for k in FIELDS if getattr(args, k) is not None}
    return g or None


def cmd_apply(args):
    src, dst = Path(args.input), Path(args.output)
    if not src.is_file():
        raise SystemExit(f"{src}: no such file")
    cfg, base = None, Path.cwd()
    if args.beats:
        import beats
        cfg = beats.load(args.beats)
        base = Path(args.beats).resolve().parent
    cli = build_grade(args)
    if cli:  # a command-line grade grades the whole clip and replaces the beats' grades
        cfg = {"grade": cli}
        base = Path.cwd()
    total = probe_duration(src)
    segs = segments(cfg, base, total)
    if not segs:
        raise SystemExit("nothing to do: no grade given (see --look, --lut, --exposure, ...) or in beats.json")
    fc, last = graph(segs, abs(segs[0][1] - total) < 0.05 and segs[0][0] == 0)
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-filter_complex", fc, "-map", f"[{last}]", "-map", "0:a?",
           "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(dst)]
    if subprocess.run(cmd).returncode:
        raise SystemExit("ffmpeg failed grading the video")
    print("ok", dst, f"({len(segs)} graded stretch{'es' if len(segs) != 1 else ''})")
    ok, rows = check(dst, src)
    for r in rows:
        for issue in r["issues"]:
            print(f"warning: t={r['t']} {issue}", file=sys.stderr)


def cmd_check(args):
    ok, rows = check(args.graded, args.against, args.n)
    print(json.dumps({"video": args.graded, "against": args.against, "ok": ok, "frames": rows}, indent=2))
    for r in rows:
        for issue in r["issues"]:
            print(f"FAIL t={r['t']} {issue}", file=sys.stderr)
    if not ok:
        raise SystemExit(1)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="grade.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("apply")
    a.add_argument("input")
    a.add_argument("output")
    a.add_argument("--beats")
    a.add_argument("--look", choices=list(LOOKS))
    a.add_argument("--lut")
    for k in ("strength", "exposure", "contrast", "saturation", "warmth"):
        a.add_argument(f"--{k}", type=float)
    a.set_defaults(fn=cmd_apply)
    c = sub.add_parser("check")
    c.add_argument("graded")
    c.add_argument("--against")
    c.add_argument("-n", type=int, default=8)
    c.set_defaults(fn=cmd_check)
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
