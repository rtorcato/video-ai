"""Put a recorded take (talking head) into the page's camera box of a finished render.

render.py runs this as `render.py compose`; you don't run it directly. The page is opened at the
render's size and drawn once per frame to find where its camera box is (the first visible element
matching --box, `.cam` by default): its inner rectangle, inside the border, and its corner radius.
ffmpeg then scales the take to cover that rectangle, cuts the rounded corners, and lays it over the
render wherever the box is on screen, following it as it slides in or out. Where no box is visible
(other beats, or a box faded below half opacity) the take is hidden, but its audio keeps playing.

The output has the render's video with the take in the box, and the take's audio. --offset S starts
the take S seconds into the render (a negative S skips the first S seconds of the take instead).
The output is as long as the render; audio past the take's end is silence.
"""
import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

GEOMETRY_JS = """({fps, n, sel}) => {
  // Inner rectangle (inside the border) and corner radius of the first visible match, in CSS px.
  const px = (v, size) => v.endsWith("%") ? parseFloat(v) / 100 * size : parseFloat(v) || 0;
  const out = [];
  for (let i = 0; i < n; i++) {
    window.render(i / fps);
    let hit = null;
    for (const el of document.querySelectorAll(sel)) {
      const b = el.getBoundingClientRect();
      if (b.width < 2 || b.height < 2) continue;
      if (b.right <= 0 || b.bottom <= 0 || b.left >= innerWidth || b.top >= innerHeight) continue;
      let op = 1, shown = true;
      for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
        const cs = getComputedStyle(e);
        if (cs.display === "none" || cs.visibility === "hidden") { shown = false; break; }
        op *= parseFloat(cs.opacity);
      }
      if (!shown || op < 0.5) continue;
      const cs = getComputedStyle(el);
      const bl = px(cs.borderLeftWidth), bt = px(cs.borderTopWidth);
      const br = px(cs.borderRightWidth), bb = px(cs.borderBottomWidth);
      const rad = px(cs.borderTopLeftRadius.split(" ")[0], b.width);
      hit = [b.left + bl, b.top + bt, b.width - bl - br, b.height - bt - bb, Math.max(0, rad - Math.max(bl, bt))];
      break;
    }
    out.push(hit);
  }
  return out;
}"""


def probe(path):
    """(width, height, fps, duration, has_audio) of a media file."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,width,height,r_frame_rate:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True)
    if out.returncode:
        raise SystemExit(f"ffprobe can't read {path}: {out.stderr.strip()}")
    info = json.loads(out.stdout)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    dur = float(info.get("format", {}).get("duration") or 0)
    if not v:
        return None, None, None, dur, has_audio
    num, den = (int(x) for x in v["r_frame_rate"].split("/"))
    return int(v["width"]), int(v["height"]), num / den, dur, has_audio


def even(x):
    return max(2, int(round(x / 2)) * 2)


def box_track(page_path, w, h, fps, n, sel, offline):
    """Per-frame (x, y, w, h, r) of the camera box in output pixels, or None where none is visible."""
    from playwright.sync_api import sync_playwright
    from parallel import launch, open_page, stage_for

    stage = stage_for(page_path, w, h)
    scale = min(w / stage[0], h / stage[1])
    with sync_playwright() as p:
        b = launch(p)
        pg = open_page(b, page_path, w, h, scale, offline, warm=n / fps)
        raw = pg.evaluate(GEOMETRY_JS, {"fps": fps, "n": n, "sel": sel})
        b.close()
    track = []
    for r in raw:
        if r is None:
            track.append(None)
            continue
        x, y, bw, bh, rad = (v * scale for v in r)
        track.append((int(round(x)), int(round(y)), even(bw), even(bh), int(round(min(rad, bw / 2, bh / 2)))))
    return track


def make_mask(path, w, h, r):
    """A white rounded rectangle on black, w x h with corner radius r, as a grey PNG."""
    cx, cy = f"(W/2-{r})", f"(H/2-{r})"
    expr = (f"255*lte(hypot(max(0,abs(X+0.5-W/2)-{cx}),max(0,abs(Y+0.5-H/2)-{cy})),{r})" if r > 0 else "255")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=black:s={w}x{h}",
                    "-vf", f"format=gray,geq=lum='{expr}'", "-frames:v", "1", str(path)], check=True)


def position_exprs(track, groups, offscreen_x):
    """Per size group, overlay x/y expressions in the frame number n: the box where that group is in use,
    offscreen elsewhere. Evaluated by overlay itself on each frame, so the take cannot drift a frame or two
    off the box the way sendcmd can when overlay queues frames."""
    exprs = []
    for size in groups:
        runs = []  # [first frame, last frame, x, y]
        for i, box in enumerate(track):
            if box and box[2:] == size:
                if runs and runs[-1][1] == i - 1 and runs[-1][2:] == [box[0], box[1]]:
                    runs[-1][1] = i
                else:
                    runs.append([i, i, box[0], box[1]])
        x = "+".join([str(offscreen_x)] + [f"between(n,{a},{b})*{bx - offscreen_x}" for a, b, bx, _ in runs])
        y = "+".join(["0"] + [f"between(n,{a},{b})*{by}" for a, b, _, by in runs if by])
        exprs.append((x, y))
    return exprs


def ffmpeg_major():
    out = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout
    m = re.match(r"ffmpeg version n?(\d+)\.", out)
    return int(m.group(1)) if m else 0


def compose(page, render, take, out, offset=0.0, sel=".cam", offline=False):
    page, render, take, out = (Path(p).resolve() for p in (page, render, take, out))
    w, h, fps, dur, _ = probe(render)
    if not w:
        raise SystemExit(f"{render.name} has no video stream")
    tw, _, _, _, take_audio = probe(take)
    if not tw:
        raise SystemExit(f"{take.name} has no video stream")
    n = int(round(dur * fps))
    track = box_track(page, w, h, fps, n, sel, offline)
    groups = sorted({b[2:] for b in track if b})
    if not groups:
        raise SystemExit(f"No visible {sel!r} element anywhere in {page.name}: nothing to put the take in. "
                         "Pass --box with the camera box's CSS selector.")
    print(f"camera box on {sum(1 for b in track if b)} of {n} frames, {len(groups)} size(s): "
          + ", ".join(f"{bw}x{bh} r{r}" for bw, bh, r in groups))

    with tempfile.TemporaryDirectory(prefix="compose_") as tmp:
        tmp = Path(tmp)
        exprs = position_exprs(track, groups, w + 16)
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(render)]
        if offset < 0:
            cmd += ["-ss", f"{-offset:.6f}"]
        cmd += ["-i", str(take)]
        shift = f"+{offset:.6f}/TB" if offset > 0 else ""
        splits = "".join(f"[tk{k}]" for k in range(len(groups)))
        f = [f"[1:v]fps={fps:.6f},setpts=PTS-STARTPTS{shift},format=yuva420p"
             + (f",split={len(groups)}{splits}" if len(groups) > 1 else "[tk0]")]
        f.append("[0:v]null[v0]")
        for k, (bw, bh, r) in enumerate(groups):
            make_mask(tmp / f"mask{k}.png", bw, bh, r)
            cmd += ["-loop", "1", "-i", str(tmp / f"mask{k}.png")]
            m = 2 + k
            f.append(f"[tk{k}]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},setsar=1[s{k}]")
            f.append(f"[{m}:v]format=gray[m{k}]")
            f.append(f"[s{k}][m{k}]alphamerge[a{k}]")
            x, y = exprs[k]
            f.append(f"[v{k}][a{k}]overlay=x='{x}':y='{y}':eval=frame:eof_action=pass:repeatlast=0:format=auto[v{k + 1}]")
        vout = f"[v{len(groups)}]"
        maps = ["-map", vout]
        if take_audio:
            delay = f"adelay={int(round(offset * 1000))}:all=1," if offset > 0 else ""
            f.append(f"[1:a]asetpts=PTS-STARTPTS,{delay}apad[aout]")
            maps += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
        else:
            print(f"warning: {take.name} has no audio; the output keeps the render's audio, if any")
            maps += ["-map", "0:a?", "-c:a", "copy"]
        # The graph goes in a file: a long moving-box track would overflow one argv string.
        (tmp / "graph.txt").write_text(";".join(f))
        graph_opt = "-/filter_complex" if ffmpeg_major() >= 7 else "-filter_complex_script"
        cmd += [graph_opt, str(tmp / "graph.txt"), *maps, "-t", f"{dur:.6f}", "-r", f"{fps:.6f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", str(out)]
        r = subprocess.run(cmd)
        if r.returncode:
            raise SystemExit("ffmpeg failed to compose the take")
    print("ok", out)
    return out


def main(args, offline=False):
    ap = argparse.ArgumentParser(prog="render.py compose", description=__doc__.split("\n\n")[0])
    ap.add_argument("page", help="the page the render was made from (index.html)")
    ap.add_argument("render", help="the rendered video (render.py video output)")
    ap.add_argument("take", help="the recorded take (any video ffmpeg reads)")
    ap.add_argument("out", help="output .mp4")
    ap.add_argument("--offset", type=float, default=0.0,
                    help="seconds into the render where the take starts; negative skips into the take")
    ap.add_argument("--box", default=".cam", help="CSS selector of the camera box (default .cam)")
    a = ap.parse_args(args)
    compose(a.page, a.render, a.take, a.out, a.offset, a.box, offline)
