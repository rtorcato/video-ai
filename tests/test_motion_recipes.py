"""The recipes in skills/video-basic/references/motion.md run as written: each one passes `render.py check`,
draws, moves, and gives the same frame for the same t whatever was drawn before it (render.py films segments
out of order), within the anti-aliasing tolerance `check` uses.

Run from the repo root: python -m unittest discover -s tests
"""
import contextlib
import io
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "video-basic"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(ROOT / "scripts"))
import check  # noqa: E402
import parallel  # noqa: E402
import vendor_fonts  # noqa: E402

try:
    import playwright  # noqa: F401
    HAVE_BROWSER = True
except ImportError:
    HAVE_BROWSER = False

MD = (SKILL / "references" / "motion.md").read_text(encoding="utf-8")
FENCE = r"^```{}\n(.*?)^```$"
RECIPES = re.findall(r"^### ([^\n]+)\n(?:(?!^###? ).)*?" + FENCE.format("js"), MD, re.M | re.S)
TIMES = (0.45, 1.3, 2.6, 4.0)
DURATION = 4  # `render.py check` samples 8 frames across window.DURATION


class Listing(unittest.TestCase):
    def test_the_table_and_the_recipes_match(self):
        listed = re.findall(r"^\| \[([^\]]+)\]\(#[\w-]+\)", MD, re.M)
        self.assertEqual(listed, [name for name, _ in RECIPES])

    def test_regenerating_fonts_css_keeps_the_local_families(self):
        css = (SKILL / "scripts" / "fonts" / "fonts.css").read_text(encoding="utf-8")
        for rule in vendor_fonts.local_rules():
            self.assertIn(rule, css)


@unittest.skipUnless(HAVE_BROWSER, "needs playwright")
class Recipes(unittest.TestCase):
    def test_each_recipe_draws_moves_and_is_deterministic(self):
        from playwright.sync_api import sync_playwright

        helpers = re.search(FENCE.format("js"), MD, re.M | re.S).group(1)
        css = "".join(re.findall(FENCE.format("css"), MD, re.M | re.S))
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
            shutil.copytree(SKILL / "scripts" / "fonts", Path(tmp) / "fonts")
            page = Path(tmp) / "index.html"
            page.write_text(
                '<!doctype html><meta charset="utf-8"><link href="fonts/fonts.css" rel="stylesheet">'
                "<style>html,body{margin:0;overflow:hidden;background:var(--bg)}"
                "#stage{position:relative;width:1920px;height:1080px;overflow:hidden}" + css + "</style>"
                '<div id="stage"></div><script>' + helpers + "</script>", encoding="utf-8")
            browser = parallel.launch(p)
            for name, body in RECIPES:
                with self.subTest(recipe=name):
                    errors = []
                    pg = browser.new_page(viewport={"width": 1920, "height": 1080})
                    pg.on("pageerror", lambda e: errors.append(str(e)))
                    pg.goto(page.as_uri())
                    pg.evaluate(f"window.draw = window.render = (() => {{\n{body}\nreturn draw;\n}})();"
                                f"window.DURATION = {DURATION}")

                    def frame(t):
                        pg.evaluate(f"draw({t})")
                        return pg.screenshot()

                    for t in TIMES:
                        frame(t)
                    pg.evaluate("document.fonts.ready.then(() => true)")
                    first = [frame(t) for t in TIMES]
                    again = [frame(t) for t in reversed(TIMES)][::-1]
                    self.assertEqual(errors, [])
                    report, failures = io.StringIO(), io.StringIO()
                    try:
                        with contextlib.redirect_stdout(report), contextlib.redirect_stderr(failures):
                            check.check(pg, check.sample_times(pg, None), name)
                    except SystemExit:
                        self.fail("render.py check:\n" + failures.getvalue())
                    self.assertGreater(len(set(first)), 1, "nothing moved")
                    for t, a, b in zip(TIMES, first, again):
                        differs = 0 if a == b else pg.evaluate(check.DIFF, [check._png_url(a), check._png_url(b)])
                        self.assertLessEqual(differs, check.DIFF_LIMIT, f"t={t} depends on what was drawn before it")
                    pg.close()
            browser.close()


if __name__ == "__main__":
    unittest.main()
