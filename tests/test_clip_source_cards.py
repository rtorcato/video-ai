"""Clip and source-card overlays in styles A (Graphite), B (Broadsheet) and C (Signal).

Hard rules: a clip with no credit and a source card with no source line do not render (create() throws, validate()
lists why); a card carries at most 2 highlights. Looks: the highlight colours and their contrast figures from the
design spec, a mark that never breaks across lines, the sweep timing (600 ms after the card lands, 400 ms each, 300 ms
apart), the 300 ms credit delay after a hard cut, glass at 0.84 or more on A, flat fills only on C.

The first tests read files; the browser ones need Playwright and Chrome (CI has them) and skip without.
Run from the repo root: python -m unittest discover -s tests
"""
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "video-basic" / "scripts"
TEMPLATE = ROOT / "skills" / "video-basic" / "templates" / "overlay-clips"
THEMES = {"graphite": "overlay_style_graphite.js", "broadsheet": "overlay_style_broadsheet.js", "signal": "overlay_style_signal.js"}
MARK = {"graphite": "rgb(168, 152, 255)", "broadsheet": "rgb(196, 232, 214)", "signal": "rgb(212, 255, 58)"}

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


class SpecFigures(unittest.TestCase):
    def test_highlight_tokens_are_in_the_themes(self):
        for token, f in (("#A898FF", "graphite"), ("#121317", "graphite"), ("#C4E8D6", "broadsheet"),
                         ("#0B7A55", "broadsheet"), ("#D4FF3A", "signal")):
            self.assertIn(token, (SCRIPTS / THEMES[f]).read_text(), f"{token} missing from {f}")

    def test_contrast_figures_from_the_spec_hold(self):
        self.assertGreaterEqual(contrast("#121317", "#A898FF"), 7.6)
        self.assertGreaterEqual(contrast("#15171B", "#C4E8D6"), 13.5)  # the spec rounds 13.55 to 13.6
        self.assertGreaterEqual(contrast("#0B0B0B", "#D4FF3A"), 17.0)

    def test_the_template_loads_all_three_themes_and_validates_its_timeline(self):
        page = (TEMPLATE / "index.html").read_text()
        for f in THEMES.values():
            self.assertIn(f, page)
        segs = json.loads((TEMPLATE / "beats.json").read_text())["overlayStyle"]["segments"]
        self.assertEqual([s["type"] for s in segs], ["clip", "clip", "source", "source"])

    def test_the_rules_are_in_the_engine(self):
        src = (SCRIPTS / "overlay_styles.js").read_text()
        self.assertIn("no credit, no render", src)
        self.assertIn("MAX_HIGHLIGHTS = 2", src)


def png(path, w, h):
    """A plain white PNG, enough to give a screenshot a size."""
    raw = b"".join(b"\x00" + b"\xff\xff\xff" * w for _ in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)  # noqa: E731
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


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

# One timeline: full clip 2-7, inset clip 12-17, article 22-27, quote 32-37.
SEGMENTS = [
    {"type": "clip", "start": 2, "end": 7, "layout": "full", "credit": "Placeholder keynote, 2007", "licence": "fair-use-claim"},
    {"type": "clip", "start": 12, "end": 17, "layout": "inset", "clip": "site", "licence": "Pexels"},
    {"type": "source", "start": 22, "end": 27, "kind": "article", "source": "Example News, 12 Oct 2026", "headline": "Small models",
     "paragraphs": ["Open models running on a laptop now trail the frontier by only a few months, down from a year."],
     "highlights": ["on a laptop", "only a few months"]},
    {"type": "source", "start": 32, "end": 37, "kind": "quote", "source": "Keynote transcript", "who": "Placeholder Name",
     "text": "We think most of the work will happen on the device, not in a data centre.", "highlights": ["on the device"]},
]
CLIPS = [{"id": "site", "credit": "Aerial, data centre build", "licence": "Pexels"}]
PAGE = """<!doctype html><meta charset=utf-8><body><div id=stage style="position:absolute;inset:0"></div>
<script src="overlay_styles.js"></script><script src="%s"></script>
<script>window.CFG=%s;window.OV=OverlayStyles.create({host:document.getElementById('stage'),W:1920,H:1080,config:CFG})</script>"""


@unittest.skipUnless(HAVE_BROWSER, "needs playwright")
class InBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SCRIPTS))
        from parallel import launch
        from playwright.sync_api import sync_playwright
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        for f in ["overlay_styles.js", *THEMES.values()]:
            (cls.dir / f).write_text((SCRIPTS / f).read_text())
        png(cls.dir / "shot.png", 1000, 500)
        cls.pw = sync_playwright().start()
        cls.browser = launch(cls.pw)
        cls.page = cls.browser.new_page(viewport={"width": 1920, "height": 1080})

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.tmp.cleanup()

    def load(self, style, segments=None, **extra):
        cfg = {"style": style, "fps": 30, "duration": 40, "minGap": 3, "segments": segments or SEGMENTS, "clips": CLIPS, **extra}
        (self.dir / "page.html").write_text(PAGE % (THEMES[style], json.dumps(cfg)))
        self.page.goto((self.dir / "page.html").as_uri())

    def draw(self, t, js="0"):
        return self.page.evaluate(f"OV.draw({t}).then(() => {js})")

    def text(self, t):
        return self.draw(t, "document.querySelector('.ovs-ov').innerText")

    def shown(self, t, needle):
        """True when an element holding `needle` is on screen: not display:none, hidden or fully transparent."""
        return self.draw(t, f"""[...document.querySelectorAll('.ovs-ov *')].some(e => {{
            if (![...e.children].every(c => !c.textContent.includes('{needle}')) || !e.textContent.includes('{needle}')) return false;
            for (let n = e; n && n.id !== 'stage'; n = n.parentElement) {{
                const c = getComputedStyle(n);
                if (c.display === 'none' || c.visibility === 'hidden' || parseFloat(c.opacity) < 0.05) return false;
            }}
            return true }})""")

    def each_style(self):
        for style in THEMES:
            self.load(style)
            yield style

    # ---- the hard rules ----
    def test_a_clip_with_no_credit_does_not_render(self):
        self.load("graphite")
        bad = [{"type": "clip", "start": 2, "end": 7, "layout": "full", "licence": "own"}]
        errors = self.page.evaluate(f"OverlayStyles.validate({{segments: {json.dumps(bad)}}})")
        self.assertEqual(len(errors), 1)
        self.assertIn("no credit", errors[0])
        for style in THEMES:
            self.load(style)
            threw = self.page.evaluate(f"""(() => {{ try {{ OverlayStyles.create({{host: document.body, W: 1920, H: 1080,
                style: '{style}', config: {{segments: {json.dumps(bad)}}}}}); return '' }} catch (e) {{ return e.message }} }})()""")
            self.assertIn("no credit, no render", threw, style)

    def test_a_blank_credit_counts_as_none(self):
        self.load("signal")
        bad = [{"type": "clip", "start": 2, "end": 7, "credit": "   "}]
        self.assertEqual(len(self.page.evaluate(f"OverlayStyles.validate({{segments: {json.dumps(bad)}}})")), 1)

    def test_credit_and_licence_can_come_from_clips_json(self):
        self.load("broadsheet")
        self.assertEqual(self.page.evaluate("OverlayStyles.validate(CFG)"), [])
        self.assertIn("Aerial, data centre build", self.text(14))

    def test_a_generated_file_is_not_tagged_own_footage(self):
        made = {"id": "site", "credit": "Generated with Google Flow", "licence": "own", "source": "generated"}
        for style in THEMES:
            for layout in ("full", "inset"):
                seg = [{"type": "clip", "start": 12, "end": 17, "layout": layout, "clip": "site"}]
                self.load(style, segments=seg, clips=[made])
                text = self.text(14).lower()
                self.assertIn("ai generated", text, (style, layout))
                self.assertNotIn("own footage", text, (style, layout))
                self.assertNotIn("archive", text, (style, layout))
                self.load(style, segments=seg, clips=[{**made, "source": "local"}])
                text = self.text(14).lower()
                self.assertIn("own footage", text, (style, layout))
                self.assertNotIn("ai generated", text, (style, layout))

    def test_a_source_card_with_no_source_line_does_not_render(self):
        self.load("graphite")
        for field in ("article", "quote"):
            seg = dict(SEGMENTS[2] if field == "article" else SEGMENTS[3])
            del seg["source"]
            errors = self.page.evaluate(f"OverlayStyles.validate({{segments: {json.dumps([seg])}}})")
            self.assertTrue(any("no source line" in e for e in errors), field)

    def test_at_most_two_highlights_per_card(self):
        self.load("signal")
        seg = dict(SEGMENTS[3], highlights=["the work", "on the device", "a data centre"])
        errors = self.page.evaluate(f"OverlayStyles.validate({{segments: {json.dumps([seg])}}})")
        self.assertTrue(any("at most 2" in e for e in errors))
        self.assertEqual(self.page.evaluate("OverlayStyles.validate(CFG)"), [])

    def test_a_highlight_must_be_in_the_text(self):
        self.load("signal")
        seg = dict(SEGMENTS[3], highlights=["not in the quote"])
        errors = self.page.evaluate(f"OverlayStyles.validate({{segments: {json.dumps([seg])}}})")
        self.assertTrue(any("is not in the text" in e for e in errors))

    def test_lint_warns_on_a_long_clip_and_a_long_quote_and_passes_the_demo(self):
        self.load("graphite")
        self.assertEqual(self.page.evaluate("OV.warnings.filter(w => /clip|source/.test(w))"), [])
        long = [dict(SEGMENTS[0], end=11.5), dict(SEGMENTS[3], start=30, end=35, text=" ".join(["word"] * 40), highlights=[])]
        warns = self.page.evaluate(f"OverlayStyles.lint({{segments: {json.dumps(long)}}})")
        self.assertTrue(any("keep a clip to 8 s" in w for w in warns), warns)
        self.assertTrue(any("40 words" in w for w in warns), warns)

    def test_hold_is_two_seconds_plus_035_a_word_clamped_to_4_to_8(self):
        self.load("graphite")
        hold = lambda words: self.page.evaluate(f"OverlayStyles.sourceHold({{type: 'source', sentence: '{' '.join(['w'] * words)}'}})")  # noqa: E731
        self.assertAlmostEqual(hold(3), 4.0)  # 3.05 is under the floor
        self.assertAlmostEqual(hold(10), 5.5)
        self.assertAlmostEqual(hold(40), 8.0)

    def test_clip_audio_is_muted_unless_it_is_ducked_to_minus_18_db(self):
        self.load("graphite")
        plan = self.page.evaluate("OverlayStyles.audioPlan({segments: [{type: 'clip', start: 1, end: 5, credit: 'x'}, {type: 'clip', start: 9, end: 14, credit: 'y', clipAudio: 'duck'}]})")
        self.assertEqual([p["mode"] for p in plan], ["mute", "duck"])
        self.assertEqual([p["gainDb"] for p in plan], [None, -18])

    # ---- the looks ----
    def test_credit_and_licence_show_300_ms_after_the_cut(self):
        for style in self.each_style():
            self.assertFalse(self.shown(2.1, "Placeholder keynote"), f"{style}: the credit is up at the cut")  # 300 ms later
            self.assertGreater(self.draw(2.1, "document.querySelector('.ovs-ov svg') ? 1 : 0"), 0, f"{style}: no picture at the cut")
            self.assertTrue(self.shown(2.7, "Placeholder keynote"), style)
            self.assertIn("fair use", self.text(2.7).lower(), style)
            self.assertTrue(self.shown(6.9, "Placeholder keynote"), f"{style}: the credit stays to the cut back")
            self.assertEqual(self.text(7.5).strip(), "", style)

    def test_inset_shows_credit_and_licence_under_the_frame(self):
        for style in self.each_style():
            at = self.text(14).lower()
            self.assertIn("aerial, data centre build", at, style)
            self.assertIn("pexels licence", at, style)

    def test_the_url_is_never_shown(self):
        self.load("broadsheet", [dict(SEGMENTS[0], url="https://secret.example/watch?v=1", clip=None)])
        self.assertNotIn("secret.example", self.text(4))

    def test_source_line_is_always_shown(self):
        for style in self.each_style():
            self.assertIn("example news, 12 oct 2026", self.text(25).lower(), style)
            self.assertIn("keynote transcript", self.text(35).lower(), style)

    def test_highlights_sweep_in_order_600_ms_after_landing_over_400_ms_300_ms_apart(self):
        widths = "[...document.querySelectorAll('.ovs-ov span > i')].map(i => parseFloat(i.style.width) || 0)"
        for style in self.each_style():
            self.assertEqual(self.draw(22 + 0.9, widths), [0, 0], f"{style}: nothing marked before 600 ms after landing")
            w = self.draw(22 + 1.15, widths)
            self.assertTrue(0 < w[0] < 100 and w[1] == 0, f"{style}: first sweeping, second waiting: {w}")
            w = self.draw(22 + 1.5, widths)
            self.assertTrue(w[0] == 100 and w[1] == 0, f"{style}: first done, 300 ms gap: {w}")
            w = self.draw(22 + 1.85, widths)
            self.assertTrue(w[0] == 100 and 0 < w[1] < 100, f"{style}: second sweeping: {w}")
            self.assertEqual(self.draw(22 + 2.4, widths), [100, 100], style)

    def test_highlight_colours_and_the_phrase_never_breaks_across_lines(self):
        for style in self.each_style():
            look = self.draw(25, """(() => [...document.querySelectorAll('.ovs-ov span > i')].map(i => [getComputedStyle(i).backgroundColor,
                getComputedStyle(i.parentElement).whiteSpace, i.parentElement.getClientRects().length])
                )()""")
            self.assertEqual(len(look), 2, style)
            for colour, space, rects in look:
                self.assertEqual(colour, MARK[style], style)
                self.assertEqual(space, "nowrap", style)
                self.assertEqual(rects, 1, f"{style}: a marked phrase broke across lines")

    def test_box_highlights_land_in_image_pixels_on_the_screenshot_as_published(self):
        seg = {"type": "source", "start": 22, "end": 27, "kind": "article", "source": "Example News", "image": "shot.png",
               "highlights": [[100, 100, 500, 50]]}
        for style in THEMES:
            self.load(style, [seg])
            box = self.draw(25, "(() => { const i = document.querySelector('.ovs-ov img').parentElement.querySelector('i'); return [i.style.left, i.style.top, i.style.width, i.style.height] })()")
            self.assertEqual(box, ["10%", "20%", "50%", "10%"], style)
            self.assertEqual(self.draw(25, "document.querySelectorAll('.ovs-ov img').length"), 1, f"{style}: the screenshot is drawn once, unaltered")

    def test_a_card_enters_on_the_v1_cards_and_leaves_in_200_ms(self):
        for style in self.each_style():
            self.assertNotEqual(self.text(22.05).strip(), "", style)
            self.assertEqual(self.text(27.05).strip(), "", style)
            # 100 ms before the end it is on its way out, not yet gone.
            self.assertNotEqual(self.text(26.9).strip(), "", style)

    def test_graphite_glass_stays_at_084_or_more_on_clip_and_source_cards(self):
        self.load("graphite")
        for t in (4, 14, 25, 35):
            alphas = self.draw(t, """[...document.querySelectorAll('.ovs-ov .glass')].map(e => {
                const m = getComputedStyle(e).backgroundColor.match(/[\\d.]+/g); return m.length > 3 ? +m[3] : 1 })""")
            self.assertTrue(alphas, f"no glass at {t}")
            self.assertTrue(all(a >= 0.84 for a in alphas), f"glass below .84 at {t}: {alphas}")

    def test_signal_stays_flat_on_clip_and_source_cards_mid_motion_included(self):
        self.load("signal")
        for t in (2.1, 2.5, 4, 12.1, 12.2, 14, 16.9, 22.1, 22.2, 23.2, 25, 26.9, 32.1, 32.2, 33.2, 35, 36.9):
            self.assertEqual(self.draw(t, FLAT), [], f"not flat at {t}")

    def test_quote_text_is_the_original_text_in_every_style(self):
        for style in self.each_style():
            flat = " ".join(self.text(35).lower().split())
            self.assertIn("we think most of the work will happen on the device", flat.replace("“", ""), style)


if __name__ == "__main__":
    unittest.main()
