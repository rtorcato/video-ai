"""The publish kit: a thumbnail, a PUBLISH.md (titles, description, chapters) and a short loop for READMEs.

render.py runs these; you don't call this file directly.

  python3 render.py thumb   <page.html> [t] [out.jpg]                  -> 1280x720 JPEG (default thumb.jpg next to the page)
  python3 render.py publish <page.html | beats.json> [PUBLISH.md]     -> title options, description, chapters
  python3 render.py loop    <page.html> <out.gif|out.webm> [start] [seconds]   -> short silent loop, 640x360 @ 15 fps
  python3 render.py kit     <page.html> [out_dir]                      -> all four: thumb.jpg, PUBLISH.md, loop.gif, loop.webm

The thumbnail is the frame at t. Without t it uses the first beat marked "thumb": true, else the first beat,
70% of the way in (after its entrance animation). The loop starts at `start` (default: the same beat's
start) and runs `seconds` (default 4).

PUBLISH.md gets a "Before you upload" note about YouTube's AI disclosure rule when the clips.json next to
beats.json lists a generated clip that may look real (any with source "generated" and not "realistic": false).

Chapters come from the beat starts, so they always match the video. YouTube only shows chapters when the
first is at 00:00, there are at least 3, and each is at least 10 seconds, so beats shorter than
--min-chapter (default 10; 0 keeps every beat) are folded into the chapter before them.
"""
import os
import re
import subprocess
import tempfile
from pathlib import Path

import beats
from parallel import ffmpeg_cmd, launch, open_page

MODES = ("thumb", "publish", "loop", "kit")
STAGE_W = 1920
THUMB_W, THUMB_H = 1280, 720
LOOP_W, LOOP_H, LOOP_FPS, LOOP_SECONDS = 640, 360, 15, 4.0
MIN_CHAPTER = 10.0
YT_TITLE_MAX = 100
YT_AI_RULE = "https://support.google.com/youtube/answer/14328491"


def plain(s):
    """On-screen text to plain text: drop *emphasis* stars, [+marks], tags and extra spaces."""
    s = re.sub(r"<[^>]+>", " ", str(s or ""))
    s = re.sub(r"\[[+-]([^\]]*)\]", r"\1", s)
    return re.sub(r"\s+", " ", s.replace("*", "")).strip()


def beat_label(b):
    for k in ("name", "title", "text", "kicker"):
        if plain(b.get(k)):
            return plain(b[k])
    return b["id"]


def stamp(seconds):
    """Seconds to a YouTube chapter timestamp: MM:SS, or H:MM:SS from an hour."""
    s = int(seconds + 1e-6)
    h, m, s = s // 3600, s // 60 % 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def chapters(data, min_len=MIN_CHAPTER):
    """[(start, label)] from the beats. A beat opens a new chapter only once the current one is at least
    min_len long, so every chapter starts on a beat, the first at 0, and is named after its first beat."""
    groups = []  # [start, end, label]
    for b in data["beats"]:
        s, e = float(b["start"]), float(b["end"])
        if groups and groups[-1][1] - groups[-1][0] < min_len:
            groups[-1][1] = e
        else:
            groups.append([s, e, beat_label(b)])
    if len(groups) > 1 and groups[-1][1] - groups[-1][0] < min_len:
        last = groups.pop()
        groups[-1][1] = last[1]  # a short last chapter joins the one before
    return [(g[0], g[2]) for g in groups]


def title_options(data):
    name, tagline = plain(data.get("name")), plain(data.get("tagline"))
    first = data["beats"][0]
    hook = plain(first.get("title") or first.get("text") or "")
    minutes = beats.duration(data) / 60
    length = f"in {round(minutes)} minutes" if minutes >= 1.5 else "in under 2 minutes"
    opts = []
    if name and tagline:
        opts.append(f"{name}: {tagline}")
    if hook and len(hook.split()) > 1:
        opts.append(f"{hook} ({name})" if name and name.lower() not in hook.lower() else hook)
    if name:
        opts.append(f"{name} explained {length}")
        opts.append(f"What is {name}? A quick tour")
    if not opts:
        opts.append(hook or "Untitled video")
    seen, out = set(), []
    for t in opts:
        t = t[:YT_TITLE_MAX].rstrip()
        if t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out


def description(data):
    lines = [plain(b.get("vo")) for b in data["beats"][:2] if plain(b.get("vo"))]
    intro = plain(data.get("tagline")) or " ".join(lines)
    return [p for p in (intro, plain(data.get("url"))) if p]


def realistic_generated(folder):
    """The generated clips in folder/clips.json that may look real. [] when there is no clips.json."""
    src = Path(folder) / "clips.json"
    if not src.is_file():
        return []
    import clips
    try:
        data = clips.load(src)
    except clips.ClipsError as e:
        raise SystemExit(str(e)) from None
    return [c for c in data["clips"] if c["source"] == "generated" and c.get("realistic", True)]


def disclosure(generated):
    """The PUBLISH.md lines reminding about YouTube's rule, or [] with no generated clip to ask about."""
    if not generated:
        return []
    names = ", ".join(f"`{c['id']}`" + (f" ({plain(c['tool'])})" if plain(c.get("tool")) else "") for c in generated)
    return ["", "## Before you upload", "",
            f"Generated footage that may look real: {names}. In YouTube Studio, under Attributes, set **AI use** to "
            "Yes if the video makes a real person appear to say or do something they didn't, alters footage of a "
            "real event or place, or shows a realistic scene that didn't happen. "
            f"[YouTube's rule]({YT_AI_RULE})."]


def publish_md(data, min_len=MIN_CHAPTER, generated=()):
    """The PUBLISH.md text: title options, then a description ready to paste, ending in the chapters."""
    chs = chapters(data, min_len)
    out = ["# Publish kit", *disclosure(generated), "", "## Title options", ""]
    out += [f"{i}. {t}" for i, t in enumerate(title_options(data), 1)]
    body = [p + "\n" for p in description(data)] + ["Chapters"] + [f"{stamp(s)} {label}" for s, label in chs]
    fence = "`" * max([3] + [len(r) + 1 for r in re.findall(r"`{3,}", "\n".join(body))])  # outlasts any ``` in beat text
    out += ["", "## Description", "", "Paste everything in the block into the video description.", "", fence + "text"]
    out += body + [fence, ""]
    if len(chs) < 3:
        out += [f"YouTube shows chapters only with 3 or more; this video has {len(chs)}. "
                "Shorten --min-chapter or drop the list.", ""]
    out += ["## Files", "", "- `thumb.jpg`: 1280x720 thumbnail", "- `loop.gif`, `loop.webm`: short silent loop for a README", ""]
    return "\n".join(out)


def pick_time(data, frac=0.7):
    """The thumbnail moment: the first beat marked "thumb": true, else the first beat, frac of the way in."""
    if not data:
        return 1.0
    b = next((b for b in data["beats"] if b.get("thumb") is True), data["beats"][0])
    return float(b["start"]) + frac * (float(b["end"]) - float(b["start"]))


def thumb(page, t, out, offline=False):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = launch(p)
        pg = open_page(b, page, THUMB_W, THUMB_H, THUMB_W / STAGE_W, offline, warm=t + 0.5)
        pg.evaluate(f"render({float(t)})")
        pg.screenshot(path=str(out), type="jpeg", quality=92)
        b.close()
    return out


def loop(page, out, start, seconds, offline=False):
    """Film [start, start+seconds) small, then encode it as a GIF (two-pass palette) or a VP9 WebM."""
    from playwright.sync_api import sync_playwright

    out = Path(out)
    if out.suffix.lower() not in (".gif", ".webm"):
        raise SystemExit(f"loop output must end in .gif or .webm, not {out.name}")
    n = max(1, int(round(seconds * LOOP_FPS)))
    with tempfile.TemporaryDirectory() as tmp:
        clip = Path(tmp) / "clip.mp4"
        ff = subprocess.Popen(ffmpeg_cmd(LOOP_FPS, clip), stdin=subprocess.PIPE)
        try:
            with sync_playwright() as p:
                b = launch(p)
                pg = open_page(b, page, LOOP_W, LOOP_H, LOOP_W / STAGE_W, offline, warm=start + seconds)
                for i in range(n):
                    pg.evaluate(f"render({start + i / LOOP_FPS:.6f})")
                    ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
                b.close()
        finally:
            ff.stdin.close()
        if ff.wait() != 0:
            raise SystemExit("ffmpeg failed filming the loop")
        if out.suffix.lower() == ".gif":
            enc = ["-vf", "split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                   "-loop", "0"]
        else:
            enc = ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "36", "-row-mt", "1", "-pix_fmt", "yuv420p", "-an"]
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(clip), *enc, str(out)])
        if r.returncode != 0:
            raise SystemExit(f"ffmpeg failed encoding {out.name}")
    return out


def _take_min_chapter(args):
    rest, val, i = [], MIN_CHAPTER, 0
    while i < len(args):
        a = args[i]
        if a == "--min-chapter" and i + 1 < len(args):
            v, i = args[i + 1], i + 2
        elif a.startswith("--min-chapter="):
            v, i = a.split("=", 1)[1], i + 1
        else:
            rest.append(a)
            i += 1
            continue
        try:
            val = float(v)
        except ValueError:
            raise SystemExit(f"bad --min-chapter value: {v!r}") from None
    return rest, val


def _num(v, what):
    try:
        return float(v)
    except ValueError:
        raise SystemExit(f"{what} must be a number of seconds, not {v!r}") from None


def _load(path):
    try:
        return beats.load(path)
    except beats.BeatsError as e:
        raise SystemExit(str(e)) from None


def _remind(generated):
    if generated:
        print(f"before you upload: {len(generated)} generated clip(s) may need YouTube's AI disclosure; see PUBLISH.md")


def main(args, prepare, offline=False):
    """args = [mode, ...] after render.py's own options. prepare(page) checks beats.json, writes beats.js and
    copies fonts; it returns the beats or None."""
    args, min_len = _take_min_chapter(args)
    mode = args[0]
    if len(args) < 2:
        raise SystemExit(__doc__)
    src = Path(args[1]).resolve()

    if mode == "publish":
        data = _load(src if src.suffix == ".json" else src.parent / "beats.json")
        out = Path(args[2]) if len(args) > 2 else src.parent / "PUBLISH.md"
        generated = realistic_generated(src.parent)
        out.write_text(publish_md(data, min_len, generated), encoding="utf-8")
        print("wrote", out)
        _remind(generated)
        return

    if not src.is_file():
        raise SystemExit(f"no such page: {src}")
    data = prepare(src)
    if mode == "thumb":
        t = _num(args[2], "t") if len(args) > 2 else pick_time(data)
        out = Path(args[3]) if len(args) > 3 else src.parent / "thumb.jpg"
        print("wrote", thumb(src, t, out.resolve(), offline), f"(t={t:g}s)")
    elif mode == "loop":
        if len(args) < 3:
            raise SystemExit(__doc__)
        start = _num(args[3], "start") if len(args) > 3 else (pick_time(data, 0) if data else 0.0)
        secs = _num(args[4], "seconds") if len(args) > 4 else LOOP_SECONDS
        print("wrote", loop(src, Path(args[2]).resolve(), start, secs, offline))
    else:  # kit
        if not data:
            raise SystemExit("kit needs a beats.json next to the page (PUBLISH.md is built from it)")
        d = Path(args[2]).resolve() if len(args) > 2 else src.parent
        os.makedirs(d, exist_ok=True)
        generated = realistic_generated(src.parent)
        (d / "PUBLISH.md").write_text(publish_md(data, min_len, generated), encoding="utf-8")
        t = pick_time(data)
        thumb(src, t, d / "thumb.jpg", offline)
        start = pick_time(data, 0)
        secs = min(LOOP_SECONDS, beats.duration(data) - start)
        loop(src, d / "loop.gif", start, secs, offline)
        loop(src, d / "loop.webm", start, secs, offline)
        print("publish kit in", d, "(PUBLISH.md, thumb.jpg, loop.gif, loop.webm)")
        _remind(generated)
