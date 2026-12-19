"""Subtitles from beats: render.py subs writes well-formed SRT and WebVTT (valid timestamps, in order,
no overlaps, short lines), and --captions burns the same cues in, readable in every template's
dark and light theme.

The browser tests need Playwright's Chromium (CI has it); they are skipped without it.
Run from the repo root: python -m unittest discover -s tests
"""
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "video-basic" / "scripts"
TEMPLATES = ROOT / "skills" / "video-basic" / "templates"
sys.path.insert(0, str(SCRIPTS))
import subs  # noqa: E402

try:
    import playwright  # noqa: F401
    HAVE_BROWSER = True
except ImportError:
    HAVE_BROWSER = False

SRT_TIME = r"(\d\d):(\d\d):(\d\d),(\d\d\d)"
VTT_TIME = r"(\d\d):(\d\d):(\d\d)\.(\d\d\d)"


def ms(m):
    h, mi, s, f = (int(x) for x in m)
    assert mi < 60 and s < 60
    return ((h * 60 + mi) * 60 + s) * 1000 + f


def parse(text, kind):
    """[(start_ms, end_ms, [lines])] from SRT or VTT text; raises AssertionError on malformed input."""
    t = SRT_TIME if kind == "srt" else VTT_TIME
    if kind == "vtt":
        assert text.startswith("WEBVTT\n\n"), "VTT must start with a WEBVTT header"
        text = text[len("WEBVTT\n\n"):]
    out = []
    for i, block in enumerate(text.strip("\n").split("\n\n"), 1):
        lines = block.split("\n")
        if kind == "srt":
            assert lines[0] == str(i), f"cue {i} numbered {lines[0]!r}"
            lines = lines[1:]
        m = re.fullmatch(f"{t} --> {t}", lines[0])
        assert m, f"bad timing line {lines[0]!r}"
        g = m.groups()
        assert lines[1:] and all(x.strip() for x in lines[1:]), f"cue {i} has no text"
        text_lines = [html.unescape(x) for x in lines[1:]] if kind == "vtt" else lines[1:]
        out.append((ms(g[:4]), ms(g[4:]), text_lines))
    return out


SAMPLE = {"beats": [
    {"id": "b1", "start": 0, "end": 2.5, "vo": "Short *line*."},
    {"id": "b2", "start": 2.5, "end": 4},
    {"id": "b3", "start": 4, "end": 12.25, "vo": "A much longer line that will never fit on two subtitle lines, so it has "
                                                  "to be split into more than one cue <with> a few & odd --> characters."},
]}


class SubsTest(unittest.TestCase):
    def check_cues(self, cs, data, max_chars=subs.MAX_CHARS):
        last = 0
        for a, z, lines in cs:
            self.assertLess(a, z)
            self.assertGreaterEqual(a, last, "cues overlap or are out of order")
            last = z
            self.assertLessEqual(len(lines), subs.MAX_LINES)
            for x in lines:
                self.assertTrue(len(x) <= max_chars or " " not in x, f"line too long: {x!r}")
        self.assertLessEqual(last, round(data["beats"][-1]["end"] * 1000))

    def test_srt_and_vtt_are_well_formed(self):
        cs = subs.cues(SAMPLE)
        for kind, text in (("srt", subs.srt(cs)), ("vtt", subs.vtt(cs))):
            with self.subTest(kind=kind):
                parsed = parse(text, kind)
                self.assertEqual(len(parsed), len(cs))
                self.check_cues(parsed, SAMPLE)

    def test_cues_follow_the_beats(self):
        cs = subs.cues(SAMPLE)
        self.assertEqual(cs[0], (0, 2500, ["Short line."]))  # stars dropped, beat timing kept
        self.assertTrue(all(a >= 4000 for a, _, _ in cs[1:]), "a beat without vo got a cue")
        self.assertGreater(len(cs), 2, "the long line wasn't split")
        self.assertEqual(cs[1][0], 4000)
        self.assertEqual(cs[-1][1], 12250)
        for (_, z, _), (a, _, _) in zip(cs[1:], cs[2:]):
            self.assertEqual(z, a, "split cues should hand over without a gap")

    def test_vtt_escapes_markup(self):
        vtt = subs.vtt(subs.cues(SAMPLE))
        self.assertIn("&lt;with&gt; a few &amp; odd --&gt;", vtt.replace("\n", " "))
        self.assertEqual(vtt.count("-->"), len(subs.cues(SAMPLE)))

    def test_every_repo_beats_file(self):
        files = [p for p in ROOT.rglob("beats.json") if "node_modules" not in p.parts and "tests" not in p.parts]
        self.assertGreater(len(files), 5)
        for p in files:
            data = json.loads(p.read_text(encoding="utf-8"))
            cs = subs.cues(data, 32)
            with self.subTest(beats=str(p.relative_to(ROOT))):
                self.check_cues(parse(subs.srt(cs), "srt") if cs else [], data, 32)
                self.check_cues(parse(subs.vtt(cs), "vtt") if cs else [], data, 32)

    def test_cli_writes_both_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "beats.json"
            shutil.copy(TEMPLATES / "beats.json", src)
            r = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), "subs", str(src), "--max-chars", "30"],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            data = json.loads(src.read_text())
            self.check_cues(parse((Path(tmp) / "subs.srt").read_text(), "srt"), data, 30)
            self.check_cues(parse((Path(tmp) / "subs.vtt").read_text(), "vtt"), data, 30)


def lum(rgb):
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def over(fg, alpha, bg):
    return tuple(f * alpha + b * (1 - alpha) for f, b in zip(fg, bg))


COLORS_JS = """() => {
  const el = document.getElementById("vai-captions"), cs = getComputedStyle(el);
  const rgba = s => { const m = s.match(/[\\d.]+/g).map(Number); return [m[0], m[1], m[2], m.length > 3 ? m[3] : 1]; };
  return {ink: rgba(cs.color), bg: rgba(cs.backgroundColor), shown: cs.display !== "none" && el.textContent.length > 0};
}"""


@unittest.skipUnless(HAVE_BROWSER, "needs playwright")
class CaptionsTest(unittest.TestCase):
    def test_captions_readable_in_every_template_and_theme(self):
        from playwright.sync_api import sync_playwright
        import beats
        import parallel

        pages = [TEMPLATES / "index.html", *sorted(TEMPLATES.glob("*/index.html"))]
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
            b = parallel.launch(p)
            for page in pages:
                work = Path(tmp) / (page.parent.name)
                work.mkdir()
                shutil.copy(page, work / "index.html")
                for js in ("overlays.js", "overlay_styles.js", *sorted(f.name for f in SCRIPTS.glob("overlay_style_*.js"))):
                    if js in page.read_text(encoding="utf-8"):
                        shutil.copy(SCRIPTS / js, work / js)
                beats.write_js(beats.load(page.parent / "beats.json"), work)
                pg = parallel.open_page(b, work / "index.html", 960, 540, 0.5, captions=[[0, 999, "Caption test"]])
                src = page.read_text(encoding="utf-8")
                themes = [t for t in ("dark", "light") if f"body.{t}{{" in src] or ["-"]
                for theme in themes:
                    with self.subTest(template=page.parent.name, theme=theme):
                        if theme != "-":
                            pg.evaluate(f"document.body.classList.remove('dark','light'); document.body.classList.add('{theme}')")
                        pg.evaluate("render(1)")
                        c = pg.evaluate(COLORS_JS)
                        self.assertTrue(c["shown"], "caption not drawn")
                        # Worst case for a see-through box: whatever is behind it is white or black.
                        ratios = [contrast(c["ink"][:3], over(c["bg"][:3], c["bg"][3], base)) for base in
                                  ((255, 255, 255), (0, 0, 0))]
                        self.assertGreaterEqual(min(ratios), 4.5, f"caption contrast {min(ratios):.2f}:1")
                pg.close()
            b.close()

    def test_burned_in_captions_change_the_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("index.html", "beats.json"):
                shutil.copy(TEMPLATES / name, Path(tmp) / name)
            render = [sys.executable, str(SCRIPTS / "render.py"), "--offline", "--size", "960x540", "stills",
                      str(Path(tmp) / "index.html"), "1.0"]
            still = Path(tmp) / "stills" / "still_1.0.jpg"
            subprocess.run(render, check=True, capture_output=True)
            plain = still.read_bytes()
            subprocess.run(render[:2] + ["--captions"] + render[2:], check=True, capture_output=True)
            self.assertNotEqual(plain, still.read_bytes(), "--captions drew nothing")


if __name__ == "__main__":
    unittest.main()
