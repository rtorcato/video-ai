"""clips.json: the reference clips and B-roll a video cuts in, checked and trimmed frame-accurately.

  python3 clips.py check <clips.json> [--allow-sharealike]            -> "ok" or every problem; warnings on stderr
  python3 clips.py trim  <clips.json> [--size WxH] [--fps N] [--id ID] [--allow-sharealike]
                                                                       -> trimmed files in clips/.cache/, one path per line

clips.json sits next to beats.json; its shape is clips.schema.json next to this file. Clip files are
read relative to clips.json. Nothing here writes the manifest: licences, and above all
'fair-use-claim', are set by hand.

Render gate: check() refuses a clip with licence 'unknown', and one with CC-BY-SA-* unless
allow_sharealike is set (render.py passes --allow-sharealike through).

Trims re-encode, because stream copy starts at the previous keyframe and is not frame-accurate
(https://ffmpeg.org/ffmpeg.html, -ss). Each is scaled and cropped to the project size, put on the
project fps (which also fixes variable-frame-rate phone footage) and stripped of audio unless
keep_audio is true. A trim is cached under clips/.cache/, keyed by the source sha256, in, out, size,
fps and keep_audio, so an unchanged clip is not encoded twice.

A file with an image extension (STILLS) is a still: it has no length of its own, so out - in is how
long it shows, and its trim is that many seconds of the one picture, silent.

A clip with source 'generated' (made by an AI tool) must name its tool.

Stdlib and ffmpeg/ffprobe only. Skills must work without the `video-ai` CLI, so this runs on its own.
"""
import hashlib
import json
import shutil
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path

import beats  # the schema checker lives there

SCHEMA_PATH = Path(__file__).resolve().parent / "clips.schema.json"
CACHE = Path("clips") / ".cache"  # relative to clips.json's folder
SHORT, LONG = 3.0, 10.0  # a clip outside this many seconds earns a warning
STILLS = (".png", ".jpg", ".jpeg", ".webp")
EPS = 1e-6


class ClipsError(ValueError):
    """clips.json failed the check; .problems lists every reason."""

    def __init__(self, path, problems):
        self.problems = problems
        super().__init__(f"{path}: {len(problems)} problem(s)\n" + "\n".join("  " + p for p in problems))


def load(path):
    """Read and parse a clips.json and check its shape (not the files). Raises ClipsError."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ClipsError(path, ["file not found"]) from None
    except json.JSONDecodeError as e:
        raise ClipsError(path, [f"not valid JSON: {e}"]) from None
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    out = []
    beats._check(data, schema, schema, "$", out)
    seen = {}
    for i, c in enumerate(data.get("clips") or [] if isinstance(data, dict) else []):
        if isinstance(c, dict):
            # The schema patterns end in `$`, which also matches before a trailing newline, so
            # 'unknown\n' would pass the shape check and then slip past the == 'unknown' gate.
            # No field that is matched, compared or used in a path may hold a control character.
            for key in ("id", "file", "source", "licence", "sha256", "tool", "model"):
                v = c.get(key)
                if isinstance(v, str) and any(ord(ch) < 32 or ord(ch) == 127 for ch in v):
                    out.append(f"clips[{i}]: {key} must not contain control characters or newlines")
        if isinstance(c, dict) and isinstance(c.get("id"), str):
            if c["id"] in seen:
                out.append(f"clips[{i}] ({c['id']}): id is already used by clips[{seen[c['id']]}]")
            seen[c["id"]] = i
    if out:
        raise ClipsError(path, out)
    return data


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def is_still(path):
    return Path(path).suffix.lower() in STILLS


def probe_duration(path):
    """Seconds of the file's container, or None when ffprobe is missing or can't read it."""
    if not shutil.which("ffprobe"):
        return None
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def check(data, base, allow_sharealike=False):
    """(problems, warnings) for parsed clips data whose files sit relative to `base`."""
    base = Path(base)
    problems, warnings = [], []
    for i, c in enumerate(data["clips"]):
        where = f"clips[{i}] ({c['id']})"
        lic = c["licence"]
        if lic == "unknown":
            problems.append(f"{where}: licence is 'unknown'; set the real licence, or drop the clip")
        elif lic.startswith("CC-BY-SA-") and not allow_sharealike:
            problems.append(f"{where}: {lic} is share-alike and would bind the whole video; pass --allow-sharealike if that is fine")
        if c["source"] == "generated" and not (c.get("tool") or "").strip():
            problems.append(f"{where}: source is 'generated' but tool is empty; name the tool that made it")
        if c.get("attribution_required") and not (c.get("credit") or "").strip():
            problems.append(f"{where}: attribution_required is true but credit is empty")
        if c["out"] <= c["in"]:
            problems.append(f"{where}: out {c['out']} must be after in {c['in']}")
        length = c["out"] - c["in"]
        if length > 0 and not SHORT <= length <= LONG:
            warnings.append(f"{where}: runs {length:g}s; clips usually work at {SHORT:g} to {LONG:g}s")
        src = base / c["file"]
        if not src.is_file():
            problems.append(f"{where}: file not found: {c['file']}")
            continue
        want = c.get("sha256")
        if want and sha256_of(src) != want:
            problems.append(f"{where}: {c['file']} does not match its sha256; the file changed since it was recorded")
        if is_still(src):
            continue  # a still has no length to run past
        dur = probe_duration(src)
        if dur is None:
            warnings.append(f"{where}: could not read the duration of {c['file']} (ffprobe missing or unreadable); skipped the in/out range check")
        elif c["out"] > dur + EPS:
            problems.append(f"{where}: out {c['out']} is past the end of {c['file']} ({dur:.2f}s)")
    return problems, warnings


def cache_key(sha, clip, w, h, fps):
    spec = f"{sha}|{clip['in']!r}|{clip['out']!r}|{w}x{h}|{fps}|{bool(clip.get('keep_audio'))}"
    return hashlib.sha256(spec.encode()).hexdigest()[:24]


def trim(clip, base, w=1920, h=1080, fps=30):
    """Cut one clip to base/clips/.cache/<id>-<key>.mp4 at the project size and fps; return the path.
    An existing cached trim is reused."""
    base = Path(base)
    src = base / clip["file"]
    out = base / CACHE / f"{clip['id']}-{cache_key(sha256_of(src), clip, w, h, fps)}.mp4"
    if out.is_file():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    size = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    still = is_still(src)
    if still:
        # The picture is read once and repeated by the loop filter, so one ffmpeg can't decode ends the run
        # (the image reader's -loop retries it for ever). From stdin, the format comes from the content, not
        # the name, and a % in the name is not a frame number.
        # -reinit_filter 0: a phone's HDR JPEG carries a second image of another size or format, which would
        # otherwise restart the filters and take over the picture.
        read, audio = ["-xerror", "-reinit_filter", "0", "-i", "pipe:0"], False
        vf = f"{size},loop=loop=-1:size=1,setpts=N/{fps}/TB,fps={fps}"
    else:
        read, audio = ["-ss", f"{clip['in']:.3f}", "-i", str(src)], clip.get("keep_audio")
        vf = f"fps={fps},{size}"
    cmd = ["ffmpeg", "-v", "error", "-y", *read, "-t", f"{clip['out'] - clip['in']:.3f}",
           "-vf", vf, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p"]
    cmd += ["-c:a", "aac", "-b:a", "192k"] if audio else ["-an"]
    part = out.with_name(out.name + ".part.mp4")
    with open(src, "rb") if still else nullcontext() as stdin:
        r = subprocess.run([*cmd, str(part)], stdin=stdin, capture_output=True, text=True)
    if r.returncode != 0:
        part.unlink(missing_ok=True)
        raise SystemExit(f"ffmpeg failed trimming {clip['id']}:\n{r.stderr.strip()[-600:]}")
    part.replace(out)
    return out


def parse(argv):
    opts = {"size": (1920, 1080), "fps": 30, "id": None, "sharealike": False}
    rest, i = [], 0
    while i < len(argv):
        a = argv[i]
        if a == "--allow-sharealike":
            opts["sharealike"] = True
        elif a in ("--size", "--fps", "--id") and i + 1 < len(argv):
            v = argv[i + 1]
            i += 1
            try:
                if a == "--size":
                    opts["size"] = tuple(int(x) for x in v.lower().split("x"))
                    if len(opts["size"]) != 2 or min(opts["size"]) < 1 or any(x % 2 for x in opts["size"]):
                        raise ValueError
                elif a == "--fps":
                    opts["fps"] = int(v)
                    if opts["fps"] < 1:
                        raise ValueError
                else:
                    opts["id"] = v
            except ValueError:
                raise SystemExit(f"bad {a} value: {v!r} (--size WxH with even numbers, --fps N)") from None
        else:
            rest.append(a)
        i += 1
    return rest, opts


def main(argv):
    rest, opts = parse(argv)
    if len(rest) != 2 or rest[0] not in ("check", "trim"):
        raise SystemExit(__doc__)
    mode, path = rest[0], Path(rest[1])
    try:
        data = load(path)
    except ClipsError as e:
        print(e, file=sys.stderr)
        return 1
    base = path.resolve().parent
    problems, warnings = check(data, base, opts["sharealike"])
    for w in warnings:
        print("warning:", w, file=sys.stderr)
    if problems:
        print(ClipsError(path, problems), file=sys.stderr)
        return 1
    if mode == "check":
        print(f"ok {path} ({len(data['clips'])} clips)")
        return 0
    clips = [c for c in data["clips"] if opts["id"] in (None, c["id"])]
    if not clips:
        raise SystemExit(f"no clip with id {opts['id']!r}")
    for c in clips:
        print(trim(c, base, *opts["size"], opts["fps"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
