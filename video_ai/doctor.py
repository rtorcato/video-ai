"""`video-ai doctor`: what the scripts need, checked up front instead of halfway through a render."""
import importlib.util
import os
import shutil
import sys
from pathlib import Path

MIN_PY = (3, 10)
CHROME_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable", "/usr/bin/chromium", "/usr/bin/chromium-browser",
]


def check_python():
    ok = sys.version_info >= MIN_PY
    return ok, f"Python {sys.version.split()[0]}", f"install Python {MIN_PY[0]}.{MIN_PY[1]} or newer"


def check_ffmpeg():
    missing = [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]
    if missing:
        return False, f"{', '.join(missing)} not on PATH", "brew install ffmpeg (macOS) or apt-get install ffmpeg (Debian/Ubuntu)"
    return True, shutil.which("ffmpeg"), ""


def check_playwright():
    if importlib.util.find_spec("playwright") is None:
        return False, "playwright is not installed", "pip install playwright (uv tool install video-ai pulls it in)"
    return True, "playwright importable", ""


def check_browser():
    chrome = os.environ.get("CHROME")
    if chrome:
        if Path(chrome).exists():
            return True, f"CHROME={chrome}", ""
        return False, f"CHROME={chrome} does not exist", "fix or unset CHROME"
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            path = p.chromium.executable_path
        if path and Path(path).exists():
            return True, f"Playwright Chromium at {path}", ""
    except Exception:
        pass
    for c in CHROME_PATHS:
        if Path(c).exists():
            return True, f"Chrome at {c}", ""
    return False, "no Chromium or Chrome found", "playwright install chromium (or install Google Chrome, or set CHROME=/path/to/chrome)"


CHECKS = [("python", check_python), ("ffmpeg", check_ffmpeg), ("playwright", check_playwright), ("chrome", check_browser)]


def run() -> int:
    bad = 0
    for name, fn in CHECKS:
        ok, detail, fix = fn()
        print(f"{'ok     ' if ok else 'MISSING'} {name}: {detail}")
        if not ok:
            bad += 1
            print(f"        fix: {fix}")
    print("all good" if not bad else f"{bad} problem(s) found")
    return 1 if bad else 0
