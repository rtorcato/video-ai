"""Open a video page in headless Chrome, and film it as parallel segments that survive an interruption.

render.py uses this; you don't run it directly (render.py starts it as `parallel.py --worker <job.json>`). A video is cut into segments of SEG_SECONDS. Several
browsers (--jobs) film segments side by side, each into <out>.parts/seg_NNNNN.mp4. A segment file
only appears once it is complete, so after a crash or Ctrl-C the next run films just the missing
ones. The parts are then joined without re-encoding and the parts folder is removed.

The parts folder keeps a key made from the page, its beats.json, the size, fps and length. If any
of those change, the old parts are thrown away. Other assets (images, fonts) aren't in the key:
pass --fresh after changing only those.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SEG_SECONDS = 5
LOCAL_SCHEMES = ("file:", "data:", "blob:", "about:")
HORIZONTAL_STAGE, VERTICAL_STAGE = (1920, 1080), (1080, 1920)


def stage_for(page_path, w, h):
    """The stage (width, height) a page is laid out on for a w x h output. Pages are designed on 1920x1080.
    A page that also has a vertical layout says so with <meta name="video-ai:stages" content="1920x1080 1080x1920">;
    an output taller than wide then uses the 1080x1920 stage and the page lays itself out for it
    (innerHeight > innerWidth). Any other page keeps the 1920x1080 stage, scaled to fit and padded."""
    if h > w:
        txt = Path(page_path).read_text(encoding="utf-8", errors="replace")
        m = re.search(r'<meta\s+name="video-ai:stages"\s+content="([^"]*)"', txt)
        if m and "1080x1920" in m.group(1).split():
            return VERTICAL_STAGE
    return HORIZONTAL_STAGE


def launch(p):
    chrome = os.environ.get("CHROME")
    if chrome:
        opts = {"executable_path": chrome}
    elif sys.platform == "darwin":
        opts = {"channel": "chrome"}  # uses the installed Google Chrome
    else:
        opts = {}
    return p.chromium.launch(args=["--force-color-profile=srgb"], **opts)


WARM_JS = """async (d) => {
  // Draw a frame every half second and force layout, so every font, weight and emoji the video uses
  // starts loading now; then wait for them all. Without this a glyph that loads lazily can show in a
  // fallback font for a few frames, and how many depends on CPU load (parallel segments differ).
  for (let t = 0; t <= d; t += 0.5) { window.render(t); void document.body.offsetHeight; await document.fonts.ready; }
  window.render(0); void document.body.offsetHeight; await document.fonts.ready;
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
}"""


def open_page(browser, page_path, w, h, scale, offline=False, warm=None, captions=None):
    """Load the page at w x h (stage scaled by `scale`) and wait for its fonts. With warm=seconds, draw
    the whole video once first so every font it uses is loaded. With offline, any request that would
    leave this machine fails the render instead of silently changing the layout. With captions (cues
    from subs.page_cues), a caption bar is drawn over every frame."""
    pg = browser.new_page(viewport={"width": round(w / scale), "height": round(h / scale)}, device_scale_factor=scale)
    blocked = []
    if offline:
        def guard(route):
            url = route.request.url
            if url.startswith(LOCAL_SCHEMES):
                route.continue_()
            else:
                blocked.append(url)
                route.abort()
        pg.route("**/*", guard)
    pg.goto(Path(page_path).resolve().as_uri())
    pg.evaluate("document.fonts.ready.then(() => true)")  # web fonts before frame 0
    pg.wait_for_timeout(600)
    if captions:
        from subs import CAPTION_JS
        pg.evaluate(CAPTION_JS, captions)
    if warm:
        pg.evaluate(WARM_JS, float(warm))
    if blocked:
        raise SystemExit("--offline: the page tried to load from the network:\n  " + "\n  ".join(sorted(set(blocked))))
    return pg


def ffmpeg_cmd(fps, out):
    return ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(fps), "-i", "-",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out)]


def _film(pg, fps, first, last, out):
    """Frames [first, last) into out, written as a temp file and renamed only when complete."""
    tmp = out.with_name(out.stem + ".tmp.mp4")
    ff = subprocess.Popen(ffmpeg_cmd(fps, tmp), stdin=subprocess.PIPE)
    try:
        for i in range(first, last):
            pg.evaluate(f"render({i / fps:.6f})")
            ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
    finally:
        ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit(f"ffmpeg failed on {out.name}")
    os.replace(tmp, out)


def _worker(page_path, w, h, scale, fps, offline, warm, segs, captions=None):
    """One browser filming a list of (index, first, last, path) segments. Runs in its own process."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = launch(p)
        pg = open_page(b, page_path, w, h, scale, offline, warm, captions)
        for k, first, last, path in segs:
            _film(pg, fps, first, last, Path(path))
            print(f"  segment {k + 1} done ({last - first} frames)", flush=True)
        b.close()
    return len(segs)


def _run_workers(parts, jobs):
    """One worker process per browser. Plain subprocesses rather than a multiprocessing pool, so
    Ctrl-C or one failing worker stops them all cleanly; finished segments stay for the next run."""
    procs = []
    try:
        for i, job in enumerate(jobs):
            spec = parts / f"worker_{i}.json"
            spec.write_text(json.dumps(job))
            procs.append(subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", str(spec)]))
        failed = False
        while procs and not failed:
            for pr in list(procs):
                code = pr.poll()
                if code is None:
                    continue
                procs.remove(pr)
                failed = failed or code != 0
            if procs and not failed:
                time.sleep(0.2)
        if failed:
            raise SystemExit("a render worker failed; finished segments are kept, run the same command to resume")
    finally:
        for pr in procs:
            pr.terminate()
        for pr in procs:
            try:
                pr.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pr.kill()


def job_key(page_path, w, h, fps, frames, captions=None):
    h_ = hashlib.sha256()
    page_path = Path(page_path)
    for f in (page_path, page_path.parent / "beats.json"):
        h_.update(f.read_bytes() if f.is_file() else b"-")
    h_.update(json.dumps([w, h, fps, frames, SEG_SECONDS] + ([captions] if captions else [])).encode())
    return h_.hexdigest()


def render_video(page_path, out, dur, fps, w, h, scale, jobs=1, offline=False, fresh=False, captions=None):
    out = Path(out).resolve()
    n = int(round(dur * fps))
    if n < 1:
        raise SystemExit("nothing to render: the duration is under one frame")
    seg = max(1, SEG_SECONDS * fps)
    segs = [(k, a, min(a + seg, n)) for k, a in enumerate(range(0, n, seg))]
    parts = out.with_name(out.stem + ".parts")
    key = job_key(page_path, w, h, fps, n, captions)
    manifest = parts / "manifest.json"
    if parts.exists() and not manifest.is_file():
        raise SystemExit(f"{parts} exists but wasn't made by render.py; move it away and run again")
    if parts.is_dir() and (fresh or json.loads(manifest.read_text()).get("key") != key):
        shutil.rmtree(parts)  # parts from another page, size or length (or --fresh): start over
    parts.mkdir(exist_ok=True)
    manifest.write_text(json.dumps({"key": key, "frames": n, "segments": len(segs)}))

    path = lambda k: parts / f"seg_{k:05d}.mp4"  # noqa: E731
    todo = [(k, a, z, str(path(k))) for k, a, z in segs if not path(k).is_file()]
    done = len(segs) - len(todo)
    jobs = max(1, min(jobs, len(todo))) if todo else 0
    print(f"{n} frames in {len(segs)} segments: {done} already done, {len(todo)} to film with {jobs} browser(s)", flush=True)
    if todo:
        _run_workers(parts, [(str(page_path), w, h, scale, fps, offline, dur, todo[i::jobs], captions)
                               for i in range(jobs)])

    listing = parts / "concat.txt"
    listing.write_text("".join(f"file '{path(k).name}'\n" for k, _, _ in segs))
    tmp = out.with_name(out.stem + ".part.mp4")
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                        "-c", "copy", "-movflags", "+faststart", str(tmp)])
    if r.returncode != 0:
        raise SystemExit("ffmpeg failed joining the segments; they are kept in " + str(parts))
    os.replace(tmp, out)
    shutil.rmtree(parts)
    return n


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        try:
            _worker(*json.loads(Path(sys.argv[2]).read_text()))
        except KeyboardInterrupt:
            sys.exit(130)
    else:
        raise SystemExit(__doc__)
