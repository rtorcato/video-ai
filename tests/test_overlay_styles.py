"""Overlay styles: the Graphite glass must stay at 0.84 opacity or higher (violet text is 4.73:1 at .84 and 3.3:1 at .74,
so lower fails WCAG AA); the engine refuses a lower one; the template lints clean and carries the licence for its fonts.

The first tests read the files; the browser ones need Playwright and Chrome (CI has them) and skip without.
Run from the repo root: python -m unittest discover -s tests
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "video-basic" / "scripts"
TEMPLATE = ROOT / "skills" / "video-basic" / "templates" / "overlay-styles"
THEME = SCRIPTS / "overlay_style_graphite.js"
ENGINE = SCRIPTS / "overlay_styles.js"
MIN_ALPHA = 0.84

try:
    import playwright  # noqa: F401
    HAVE_BROWSER = True
except ImportError:
    HAVE_BROWSER = False


class GlassOpacity(unittest.TestCase):
    def test_graphite_glass_alpha_is_at_least_084(self):
        m = re.search(r"GLASS\s*=\s*\{[^}]*\ba:\s*([\d.]+)", THEME.read_text())
        self.assertIsNotNone(m, "GLASS = { r, g, b, a } not found in overlay_style_graphite.js")
        self.assertGreaterEqual(float(m.group(1)), MIN_ALPHA)

    def test_no_literal_glass_colour_below_084(self):
        for f in (THEME, ENGINE):
            for a in re.findall(r"rgba\(\s*18\s*,\s*19\s*,\s*23\s*,\s*([\d.]+)\s*\)", f.read_text()):
                self.assertGreaterEqual(float(a), MIN_ALPHA, f"{f.name}: glass colour rgba(18,19,23,{a}) is below {MIN_ALPHA}")

    def test_engine_floor_is_084(self):
        m = re.search(r"GLASS_MIN\s*=\s*([\d.]+)", ENGINE.read_text())
        self.assertIsNotNone(m)
        self.assertEqual(float(m.group(1)), MIN_ALPHA)


class Fonts(unittest.TestCase):
    def test_instrument_serif_is_vendored_with_its_licence(self):
        fam = SCRIPTS / "fonts" / "instrumentserif"
        self.assertTrue((fam / "OFL.txt").is_file())
        self.assertTrue(list(fam.glob("*.woff2")))
        self.assertIn("Instrument Serif", (SCRIPTS / "fonts" / "fonts.css").read_text())


PAGE = """<!doctype html><meta charset=utf-8><body><div id=stage style="position:absolute;inset:0"></div>
<script src="overlay_styles.js"></script><script src="overlay_style_graphite.js"></script>
<script>window.CFG=%s;window.OV=OverlayStyles.create({host:document.getElementById('stage'),W:1920,H:1080,config:CFG})</script>"""


@unittest.skipUnless(HAVE_BROWSER, "needs playwright")
class InBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SCRIPTS))
        from parallel import launch
        from playwright.sync_api import sync_playwright
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        for f in ("overlay_styles.js", "overlay_style_graphite.js"):
            (tmp / f).write_text((SCRIPTS / f).read_text())
        cfg = json.loads((TEMPLATE / "beats.json").read_text())["overlayStyle"]
        (tmp / "index.html").write_text(PAGE % json.dumps(cfg))
        cls.pw = sync_playwright().start()
        cls.browser = launch(cls.pw)
        cls.page = cls.browser.new_page(viewport={"width": 1920, "height": 1080})
        cls.page.goto((tmp / "index.html").as_uri())

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.tmp.cleanup()

    def test_rendered_glass_card_is_at_least_084(self):
        self.page.evaluate("OV.draw(10.5)")
        alpha = self.page.evaluate("parseFloat(getComputedStyle(document.querySelector('.ovs .glass')).backgroundColor.match(/rgba\\(([^)]*)\\)/)[1].split(',')[3])")
        self.assertGreaterEqual(alpha, MIN_ALPHA)

    def test_engine_refuses_a_theme_with_lower_glass(self):
        err = self.page.evaluate("() => { try { OverlayStyles.theme('low', { glass: { r: 18, g: 19, b: 23, a: 0.74 } }); return '' } catch (e) { return e.message } }")
        self.assertIn("below 0.84", err)

    def test_template_timeline_lints_clean(self):
        self.assertEqual(self.page.evaluate("OV.warnings"), [])

    def test_lint_flags_a_timeline_that_breaks_the_rules(self):
        cfg = {"segments": [
            {"type": "lower", "start": 0, "end": 2},
            {"type": "caption", "start": 4, "end": 9, "words": [{"at": i, "w": "w"} for i in range(8)]},
        ]}
        text = " | ".join(self.page.evaluate("c => OverlayStyles.lint(c)", cfg))
        for part in ("holds 2.0 s", "2.0 s of clean talking head", "8 words"):
            self.assertIn(part, text)

    def test_caption_words_follow_their_timestamps(self):
        cur = lambda t: self.page.evaluate(  # noqa: E731
            f"OV.draw({t}).then(() => [...document.querySelectorAll('.ovs-ov span[style*=underline]')].map(e => e.textContent))")
        self.assertEqual(cur(10.3), ["what"])
        self.assertEqual(cur(12.0), ["for"])


if __name__ == "__main__":
    unittest.main()
