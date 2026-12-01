"""Film the real product: a scripted run of a local web UI, or real terminal commands, as clips and frame sequences.

  python3 capture.py web  <url> <out_dir> [--steps steps.json] [--size WxH] [--fps N] [--hold S]
  python3 capture.py term <out_dir> [--cwd DIR] [--cols N] [--rows N] [--fps N] [--size WxH] [--max-gap S] -- <command> [<command> ...]

Each command writes into <out_dir>:
  clip.mp4        H.264 clip of the run
  frames/%05d.jpg the same run as a numbered frame sequence at --fps (default 30)
  capture.meta.js the same, as a script a card page can load over file:// (see capture.js)
  capture.json    {"kind", "fps", "frames", "width", "height", "duration", "pattern"}  (what a card needs)
  session.json    (term only) the commands and the output each one really printed, with timings

web: opens <url> in headless Chrome and plays the steps in steps.json, a list of objects:
  {"do": "wait", "ms": 800}   {"do": "click", "sel": "#go"}   {"do": "fill", "sel": "input", "text": "hello"}
  {"do": "type", "sel": "input", "text": "hello"}   {"do": "press", "key": "Enter"}   {"do": "scroll", "y": 400}
  {"do": "goto", "url": "http://localhost:3000/next"}
The clip is the real page, so nothing on it is redrawn by hand. Clicks and typing are paced so they read on film.

term: runs each command through a shell, captures the real output (stdout and stderr, in order, with the
time each chunk arrived), then films a terminal replay: the command is typed, the output appears when it
did, and gaps longer than --max-gap (default 0.6s) are shortened so a slow build doesn't stall the video.
The output is the tool's own; ANSI colour codes are stripped. Commands run with NO_COLOR=1.

A card shows a capture by frame: copy capture.js next to the page; Capture.load(name, dir).show(img, t) sets an <img> to the frame for time t.

Needs: pip install playwright && playwright install chromium (or set CHROME=/path/to/chrome), ffmpeg.
"""
import html
import json
import os
import pty
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07|\r")


def launch(p):
    chrome = os.environ.get("CHROME")
    if chrome:
        opts = {"executable_path": chrome}
    elif sys.platform == "darwin":
        opts = {"channel": "chrome"}
    else:
        opts = {}
    return p.chromium.launch(args=["--force-color-profile=srgb"], **opts)


def die(msg):
    raise SystemExit("capture.py: " + msg)


def parse(argv):
    opts = {"size": (1280, 720), "fps": 30, "hold": 0.8, "cwd": None, "cols": 80, "rows": 20, "steps": None, "max_gap": 0.6}
    pos, i, cmds = [], 0, []
    while i < len(argv):
        a = argv[i]
        if a == "--":
            cmds = argv[i + 1:]
            break
        if a in ("--size", "--fps", "--hold", "--cwd", "--cols", "--rows", "--steps", "--max-gap"):
            if i + 1 >= len(argv):
                die(f"{a} needs a value")
            v = argv[i + 1]
            i += 2
            try:
                if a == "--size":
                    w, h = v.lower().split("x")
                    opts["size"] = (int(w), int(h))
                elif a in ("--fps", "--cols", "--rows"):
                    opts[a[2:]] = int(v)
                elif a in ("--hold", "--max-gap"):
                    opts[a[2:].replace("-", "_")] = float(v)
                else:
                    opts[a[2:]] = v
            except ValueError:
                die(f"bad value for {a}: {v}")
            continue
        pos.append(a)
        i += 1
    return pos, cmds, opts


def need_ffmpeg():
    if not shutil.which("ffmpeg"):
        die("ffmpeg not found (brew install ffmpeg)")


def finish(out, kind, opts, frames, duration, size):
    """Write capture.json; frames/ must already hold the sequence."""
    meta = {"kind": kind, "fps": opts["fps"], "frames": frames, "width": size[0], "height": size[1],
            "duration": round(duration, 3), "pattern": "frames/%05d.jpg"}
    (out / "capture.json").write_text(json.dumps(meta, indent=2) + "\n")
    name = out.resolve().name
    (out / "capture.meta.js").write_text(f"window.CAPTURES = window.CAPTURES || {{}}; window.CAPTURES[{json.dumps(name)}] = {json.dumps(meta)};\n")
    print(json.dumps(meta))


def encode_clip(out, fps):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(fps), "-i", str(out / "frames" / "%05d.jpg"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(out / "clip.mp4")], check=True)


def count_frames(out):
    return len(list((out / "frames").glob("*.jpg")))


# ---- web -------------------------------------------------------------------------------------------

def run_steps(page, steps):
    for n, s in enumerate(steps):
        do = s.get("do")
        try:
            if do == "wait":
                page.wait_for_timeout(int(s.get("ms", 500)))
            elif do == "goto":
                page.goto(s["url"])
            elif do == "click":
                page.locator(s["sel"]).first.hover()
                page.wait_for_timeout(250)
                page.locator(s["sel"]).first.click()
                page.wait_for_timeout(int(s.get("after", 500)))
            elif do == "fill":
                page.locator(s["sel"]).first.fill(s["text"])
            elif do == "type":
                page.locator(s["sel"]).first.click()
                page.keyboard.type(s["text"], delay=int(s.get("delay", 70)))
                page.wait_for_timeout(int(s.get("after", 300)))
            elif do == "press":
                page.keyboard.press(s["key"])
                page.wait_for_timeout(int(s.get("after", 400)))
            elif do == "scroll":
                page.mouse.wheel(0, int(s.get("y", 400)))
                page.wait_for_timeout(int(s.get("after", 500)))
            else:
                die(f"step {n}: unknown action {do!r}")
        except KeyError as e:
            die(f"step {n} ({do}): missing {e}")


def cmd_web(pos, opts):
    if len(pos) != 2:
        die("usage: capture.py web <url> <out_dir> [--steps steps.json]")
    url, out = pos[0], Path(pos[1])
    steps = json.loads(Path(opts["steps"]).read_text()) if opts["steps"] else []
    need_ffmpeg()
    from playwright.sync_api import sync_playwright
    w, h = opts["size"]
    (out / "frames").mkdir(parents=True, exist_ok=True)
    for old in (out / "frames").glob("*.jpg"):
        old.unlink()
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        browser = launch(p)
        ctx = browser.new_context(viewport={"width": w, "height": h}, record_video_dir=tmp, record_video_size={"width": w, "height": h})
        page = ctx.new_page()
        try:
            page.goto(url)
        except Exception as e:  # noqa: BLE001
            ctx.close()
            browser.close()
            die(f"could not open {url}: {str(e).splitlines()[0]}")
        page.wait_for_timeout(600)
        run_steps(page, steps)
        page.wait_for_timeout(int(opts["hold"] * 1000))
        video = page.video
        ctx.close()  # finalises the recording
        webm = Path(video.path())
        browser.close()
        raw = Path(tmp) / "raw.webm"
        shutil.move(webm, raw)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-vf", f"fps={opts['fps']}", "-q:v", "3",
                        str(out / "frames" / "%05d.jpg")], check=True)
    n = count_frames(out)
    if not n:
        die("no frames were recorded")
    encode_clip(out, opts["fps"])
    finish(out, "web", opts, n, n / opts["fps"], (w, h))


# ---- terminal --------------------------------------------------------------------------------------

def run_real(command, cwd, cols, rows):
    """Run one command in a pty so it behaves as in a terminal; return [(seconds_since_start, text)] and the exit code."""
    env = dict(os.environ, NO_COLOR="1", TERM="dumb", COLUMNS=str(cols), LINES=str(rows))
    master, slave = pty.openpty()
    t0 = time.monotonic()
    proc = subprocess.Popen(command, shell=True, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=slave, stderr=slave, close_fds=True)
    os.close(slave)
    chunks = []
    while True:
        r, _, _ = select.select([master], [], [], 0.05)
        if r:
            try:
                data = os.read(master, 4096)
            except OSError:
                break
            if not data:
                break
            chunks.append((time.monotonic() - t0, ANSI.sub("", data.decode("utf-8", "replace"))))
        elif proc.poll() is not None:
            break
    os.close(master)
    return chunks, proc.wait()


def timeline(session, typing=0.035, pause=0.5, max_gap=0.6):
    """Turn recorded sessions into replay events [(t, kind, text)] with long waits shortened. Returns events, duration."""
    ev, t = [], 0.4
    for s in session:
        ev.append((t, "cmd", s["command"]))
        t += len(s["command"]) * typing + pause
        last = 0.0
        for at, text in s["chunks"]:
            t += min(max(at - last, 0.0), max_gap)
            last = at
            ev.append((t, "out", text))
        t += 0.7
    return ev, t + 0.8


TERM_PAGE = """<!doctype html><meta charset=utf-8><style>
html,body{margin:0;height:100%;background:#0f1218}
#t{box-sizing:border-box;width:100vw;height:100vh;padding:28px 32px;overflow:hidden;color:#e6e9ef;
 font:@FS@px/1.45 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;white-space:pre-wrap;word-break:break-all}
.p{color:#7ee787}.c{color:#79c0ff}.k{display:inline-block;width:.6em;height:1.1em;background:#e6e9ef;vertical-align:-.15em}
</style><div id=t></div><script>
const EV=@EVENTS@, TYPING=@TYPING@;
const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
window.render=function(t){
  let out='', typing=false;
  for(const [at,kind,text] of EV){
    if(at>t) break;
    if(kind==='cmd'){ const n=Math.min(text.length,Math.floor((t-at)/TYPING)+1);
      out+='<span class=p>$ </span><span class=c>'+esc(text.slice(0,n))+'</span>'; typing=n<text.length; if(!typing) out+='\\n'; }
    else out+=esc(text);
  }
  if(!typing) out+='<span class=p>$ </span>';
  const el=document.getElementById('t'); el.innerHTML=out+'<span class=k></span>';
  el.scrollTop=el.scrollHeight;
};
window.render(0);
</script>"""


def cmd_term(pos, cmds, opts):
    if len(pos) != 1 or not cmds:
        die("usage: capture.py term <out_dir> [options] -- <command> [<command> ...]")
    out = Path(pos[0])
    need_ffmpeg()
    session, failed = [], []
    for c in cmds:
        chunks, code = run_real(c, opts["cwd"], opts["cols"], opts["rows"])
        session.append({"command": c, "exit": code, "chunks": [[round(a, 3), b] for a, b in chunks]})
        if code:
            failed.append((c, code))
    out.mkdir(parents=True, exist_ok=True)
    (out / "session.json").write_text(json.dumps(session, indent=2) + "\n")
    ev, dur = timeline(session, max_gap=opts["max_gap"])
    w, h = opts["size"]
    # @EVENTS@ is filled last, and "<" is escaped so captured output containing </script> cannot end the inline script.
    page_html = TERM_PAGE.replace("@FS@", str(round(h / opts["rows"] / 1.45))).replace("@TYPING@", "0.035")
    page_html = page_html.replace("@EVENTS@", json.dumps(ev).replace("<", "\\u003c"))
    (out / "terminal.html").write_text(page_html)
    (out / "frames").mkdir(exist_ok=True)
    for old in (out / "frames").glob("*.jpg"):
        old.unlink()
    from playwright.sync_api import sync_playwright
    n = max(1, int(dur * opts["fps"]))
    with sync_playwright() as p:
        browser = launch(p)
        pg = browser.new_page(viewport={"width": w, "height": h})
        pg.goto((out / "terminal.html").resolve().as_uri())
        for i in range(n):
            pg.evaluate("t => window.render(t)", i / opts["fps"])
            pg.screenshot(path=str(out / "frames" / f"{i + 1:05d}.jpg"), type="jpeg", quality=90)
        browser.close()
    encode_clip(out, opts["fps"])
    finish(out, "term", opts, n, n / opts["fps"], (w, h))
    for c, code in failed:
        print(f"capture.py: note: `{c}` exited {code}; its real output was filmed as is", file=sys.stderr)


def main(argv):
    if not argv or argv[0] not in ("web", "term"):
        print(__doc__)
        return 2
    pos, cmds, opts = parse(argv[1:])
    (cmd_web(pos, opts) if argv[0] == "web" else cmd_term(pos, cmds, opts))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
