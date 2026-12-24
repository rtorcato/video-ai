"""Overlay styles: Broadsheet keeps its tokens and contrast and its look (square paper cards, italic + 4px underline
for the current word). The Graphite glass must stay at 0.84 opacity or higher (violet text is 4.73:1 at .84 and 3.3:1 at .74,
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
BROADSHEET = SCRIPTS / "overlay_style_broadsheet.js"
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


def luminance(hex_colour):
    r, g, b = (int(hex_colour.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lin = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class Broadsheet(unittest.TestCase):
    def setUp(self):
        self.src = BROADSHEET.read_text()

    def test_tokens(self):
        for token in ("#FFFFFF", "#15171B", "#5A5F69", "#0B7A55", "#F3F4F2"):
            self.assertIn(token, self.src)

    def test_contrast_figures_from_the_spec_hold(self):
        self.assertGreaterEqual(contrast("#0B7A55", "#FFFFFF"), 5.3)
        self.assertGreaterEqual(contrast("#0B7A55", "#F3F4F2"), 4.8)
        self.assertGreaterEqual(contrast("#5A5F69", "#FFFFFF"), 6.4)
        self.assertGreaterEqual(contrast("#15171B", "#FFFFFF"), 17.9)

    def test_cards_are_opaque_and_the_engine_asks_for_no_glass_floor(self):
        self.assertRegex(self.src, r"glass:\s*null")
        self.assertNotIn("backdrop-filter", self.src)

    def test_newsreader_is_vendored_with_its_licence(self):
        fam = SCRIPTS / "fonts" / "newsreader"
        self.assertTrue((fam / "OFL.txt").is_file())
        self.assertTrue(list(fam.glob("*.woff2")))
        css = (SCRIPTS / "fonts" / "fonts.css").read_text()
        for style in ("normal", "italic"):
            self.assertRegex(css, rf"font-family: 'Newsreader';\s*font-style: {style};")

    def test_the_template_loads_both_themes(self):
        page = (TEMPLATE / "index.html").read_text()
        self.assertIn("overlay_style_graphite.js", page)
        self.assertIn("overlay_style_broadsheet.js", page)


PAGE = """<!doctype html><meta charset=utf-8><body><div id=stage style="position:absolute;inset:0"></div>
<script src="overlay_styles.js"></script><script src="overlay_style_graphite.js"></script><script src="overlay_style_broadsheet.js"></script>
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
        for f in ("overlay_styles.js", "overlay_style_graphite.js", "overlay_style_broadsheet.js"):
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

    def test_placeholder_screen_escapes_the_url(self):
        url = '<img src=x onerror="window.pwned=1">&'
        got = self.page.evaluate("""async url => {
            const host = document.createElement('div')
            const config = { style: 'graphite', segments: [{ type: 'inset', start: 0, end: 5, url }] }
            await OverlayStyles.create({ host, W: 1920, H: 1080, config }).draw(2)
            return [host.querySelector('.app .url').textContent, host.querySelectorAll('.ovs-ov img').length]
        }""", url)
        self.assertEqual(got, [url, 0])

    def test_caption_words_follow_their_timestamps(self):
        cur = lambda t: self.page.evaluate(  # noqa: E731
            f"OV.draw({t}).then(() => [...document.querySelectorAll('.ovs-ov span[style*=underline]')].map(e => e.textContent))")
        self.assertEqual(cur(10.3), ["what"])
        self.assertEqual(cur(12.0), ["for"])


@unittest.skipUnless(HAVE_BROWSER, "needs playwright")
class BroadsheetInBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SCRIPTS))
        from parallel import launch
        from playwright.sync_api import sync_playwright
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        for f in ("overlay_styles.js", "overlay_style_graphite.js", "overlay_style_broadsheet.js"):
            (tmp / f).write_text((SCRIPTS / f).read_text())
        cfg = json.loads((TEMPLATE / "beats.json").read_text())["overlayStyle"]
        cfg["style"] = "broadsheet"
        cfg["segments"][1]["words"].append({"at": 13.0, "w": "变化", "key": True})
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

    def draw(self, t, js):
        return self.page.evaluate(f"OV.draw({t}).then(() => {js})")

    def test_timeline_lints_clean(self):
        self.assertEqual(self.page.evaluate("OV.warnings"), [])

    def test_every_overlay_renders(self):
        for t in (3, 11, 20, 30, 38):
            self.assertGreater(self.draw(t, "document.querySelector('.ovs-ov').children.length"), 0, f"nothing drawn at {t}")

    def test_cards_have_square_corners(self):
        for t in (11, 20, 30):
            radii = self.draw(t, "[...document.querySelectorAll('.ovs-ov .card')].map(e => getComputedStyle(e).borderTopLeftRadius)")
            self.assertTrue(radii)
            self.assertEqual(set(radii), {"0px"})

    def test_current_word_is_italic_and_underlined_four_px_not_colour_alone(self):
        style = self.draw(10.3, """(() => { const e = [...document.querySelectorAll('.ovs-ov span')].find(s => s.textContent === 'what');
            const c = getComputedStyle(e); return [c.fontStyle, c.textDecorationLine, c.textDecorationThickness, c.color] })()""")
        self.assertEqual(style[:3], ["italic", "underline", "4px"])
        self.assertEqual(style[3], "rgb(11, 122, 85)")

    def test_cjk_word_is_underlined_but_never_faux_italic(self):
        style = self.draw(13.2, """(() => { const e = [...document.querySelectorAll('.ovs-ov span')].find(s => s.textContent === '变化');
            const c = getComputedStyle(e); return [c.fontStyle, c.textDecorationLine] })()""")
        self.assertEqual(style, ["normal", "underline"])

    def test_card_slides_up_over_500_ms_and_leaves_in_200(self):
        top = lambda t: self.draw(t, "document.querySelector('.ovs-ov .card').getBoundingClientRect().top")  # noqa: E731
        start, end = 9, 14.5
        self.assertGreater(top(start + 0.1) - top(start + 0.6), 20)  # still rising at 100 ms
        self.assertAlmostEqual(top(start + 0.6), top(start + 3), places=1)  # landed by 500 ms
        self.assertLess(float(self.draw(end - 0.05, "getComputedStyle(document.querySelector('.ovs-ov .card')).opacity")), 0.5)

    def test_waveform_played_part_is_emerald(self):
        played = self.draw(11.75, "[...document.querySelectorAll('.ovs-ov i')].filter(i => getComputedStyle(i).backgroundColor === 'rgb(11, 122, 85)').length")
        total = self.draw(11.75, "[...document.querySelectorAll('.ovs-ov i')].length")
        self.assertEqual(total, 96)
        self.assertTrue(0 < played < total)


if __name__ == "__main__":
    unittest.main()
