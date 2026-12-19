"""Overlay style C, Signal: flat fills only. No blur, glow, transparency or gradients anywhere in the theme or in what
it renders; the lime and black tokens and their 17.0:1 contrast hold; every caption word is its own pill, upcoming words
are not drawn, the current word is bigger as well as lime; motion is a 250 ms scale pop and a 200 ms scale out with no fade.

The first tests read files; the browser ones need Playwright and Chrome (CI has them) and skip without.
Run from the repo root: python -m unittest discover -s tests
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "video-basic" / "scripts"
TEMPLATE = ROOT / "skills" / "video-basic" / "templates" / "overlay-styles"
THEME = SCRIPTS / "overlay_style_signal.js"

try:
    import playwright  # noqa: F401
    HAVE_BROWSER = True
except ImportError:
    HAVE_BROWSER = False


def luminance(hex_colour):
    r, g, b = (int(hex_colour.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lin = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class SignalFiles(unittest.TestCase):
    def setUp(self):
        self.src = THEME.read_text()

    def test_tokens(self):
        for token in ("#D4FF3A", "#0B0B0B", "#FFFFFF", "#4A4A4A"):
            self.assertIn(token, self.src)

    def test_black_on_lime_is_at_least_17_to_1(self):
        self.assertGreaterEqual(contrast("#0B0B0B", "#D4FF3A"), 16.9)

    def test_theme_source_has_no_blur_glow_transparency_or_gradient(self):
        code = re.sub(r"/\*.*?\*/", "", self.src, flags=re.S)  # the header comment names what is banned
        for banned in ("blur(", "gradient", "rgba(", "opacity", "drop-shadow", "text-shadow", "backdrop-filter"):
            self.assertNotIn(banned, code, f"{banned} would break the flat look")

    def test_glass_is_null_so_the_engine_asks_for_no_floor(self):
        self.assertRegex(self.src, r"glass:\s*null")

    def test_fonts_are_the_vendored_ofl_families(self):
        for fam in ("archivo", "spacemono"):
            self.assertTrue((SCRIPTS / "fonts" / fam / "OFL.txt").is_file(), fam)
        css = (SCRIPTS / "fonts" / "fonts.css").read_text()
        self.assertRegex(css, r"font-family: 'Archivo';[^}]*font-weight: 600 900;[^}]*font-stretch: 100% 125%")
        self.assertIn("Noto Sans SC", self.src)

    def test_the_template_loads_the_theme(self):
        self.assertIn("overlay_style_signal.js", (TEMPLATE / "index.html").read_text())


PAGE = """<!doctype html><meta charset=utf-8><body><div id=stage style="position:absolute;inset:0"></div>
<script src="overlay_styles.js"></script><script src="overlay_style_signal.js"></script>
<script>window.CFG=%s;window.OV=OverlayStyles.create({host:document.getElementById('stage'),W:1920,H:1080,config:CFG})</script>"""

FLAT = """[...document.querySelectorAll('.ovs-ov *')].flatMap(e => {
  const c = getComputedStyle(e), bad = [];
  if (parseFloat(c.opacity) < 1) bad.push('opacity ' + c.opacity);
  if (c.filter !== 'none') bad.push('filter ' + c.filter);
  if (c.backdropFilter && c.backdropFilter !== 'none') bad.push('backdrop-filter');
  if (/gradient/.test(c.backgroundImage)) bad.push('gradient');
  if (c.textShadow !== 'none') bad.push('text-shadow');
  for (const m of c.boxShadow.matchAll(/(-?\\d+)px (-?\\d+)px (\\d+)px/g)) if (+m[3] !== 0) bad.push('soft shadow ' + m[0]);
  return bad.map(b => e.tagName + ': ' + b);
})"""


@unittest.skipUnless(HAVE_BROWSER, "needs playwright")
class SignalInBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SCRIPTS))
        from parallel import launch
        from playwright.sync_api import sync_playwright
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        for f in ("overlay_styles.js", "overlay_style_signal.js"):
            (tmp / f).write_text((SCRIPTS / f).read_text())
        cfg = json.loads((TEMPLATE / "beats.json").read_text())["overlayStyle"]
        cfg["style"] = "signal"
        cfg["segments"][1]["words"].append({"at": 13.0, "w": "变化"})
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

    def test_every_overlay_renders_flat_at_rest_and_mid_motion(self):
        # 3.1 and 9.1 are 100 ms into the lower third and the caption: mid pop-in. 5.4 is mid exit.
        for t in (3, 3.1, 5.4, 9.1, 11, 20, 30, 36.1, 38):
            self.assertGreater(self.draw(t, "document.querySelector('.ovs-ov').children.length"), 0, f"nothing drawn at {t}")
            self.assertEqual(self.draw(t, FLAT), [], f"not flat at {t}")

    def test_caption_words_are_separate_pills_and_upcoming_words_are_hidden(self):
        pills = lambda t: self.draw(t, "[...document.querySelectorAll('.ovs-ov .disp')].map(e => e.textContent)")  # noqa: E731
        self.assertEqual(pills(9.6), ["So"])
        self.assertEqual(pills(10.3), ["So", "what"])
        self.assertEqual(pills(12.0)[:3], ["So", "what", "actually"])
        self.assertNotIn("changes?", pills(10.3))
        radius = self.draw(10.3, "getComputedStyle(document.querySelector('.ovs-ov .disp')).borderTopLeftRadius")
        self.assertEqual(radius, "999px")

    def test_current_word_is_bigger_and_lime_not_colour_alone(self):
        look = self.draw(10.3, """(() => { const p = [...document.querySelectorAll('.ovs-ov .disp')].map(e => getComputedStyle(e));
            return p.map(c => [c.fontSize, c.backgroundColor]) })()""")
        self.assertEqual(look[0], ["58px", "rgb(255, 255, 255)"])
        self.assertEqual(look[1], ["96px", "rgb(212, 255, 58)"])

    def test_waveform_played_lime_unplayed_4a4a4a(self):
        colours = self.draw(11.75, "[...document.querySelectorAll('.ovs-ov i')].map(i => getComputedStyle(i).backgroundColor)")
        self.assertEqual(len(colours), 30)
        self.assertEqual(set(colours), {"rgb(212, 255, 58)", "rgb(74, 74, 74)"})

    def test_card_pops_in_250_ms_and_out_in_200_ms_by_scale_alone(self):
        scale = lambda t: self.draw(t, """(() => { const m = new DOMMatrix(getComputedStyle(document.querySelector('.ovs-ov > div')).transform); return m.a })()""")  # noqa: E731
        start, end = 1.0, 5.5  # the lower third
        self.assertAlmostEqual(scale(start), 0.8, places=2)  # starts at 0.8
        self.assertGreater(scale(start + 0.15), 0.8)
        self.assertAlmostEqual(scale(start + 0.4), 1.0, places=2)  # landed
        self.assertLess(scale(end - 0.1), 0.95)  # shrinking out

    def test_cjk_caption_uses_the_sans_cjk_fallback(self):
        family = self.draw(13.2, "[...document.querySelectorAll('.ovs-ov .disp')].map(e => getComputedStyle(e).fontFamily).pop()")
        self.assertIn("Noto Sans SC", family)

    def test_chapter_is_a_full_lime_screen(self):
        bg = self.draw(38, "getComputedStyle(document.querySelector('.ovs-ov > div')).backgroundColor")
        self.assertEqual(bg, "rgb(212, 255, 58)")


if __name__ == "__main__":
    unittest.main()
