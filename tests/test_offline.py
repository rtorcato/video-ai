"""Renders need no network: no page loads remote assets, the vendored fonts are complete and licensed,
and there is one render.py per skill.

Run from the repo root: python -m unittest discover -s tests
"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "skills" / "video-basic" / "scripts" / "fonts"
sys.path.insert(0, str(FONTS.parent))
import parallel  # noqa: E402

REMOTE = re.compile(r"""(?:<link[^>]+href|<script[^>]+src|<img[^>]+src|@import\s+url\(|url\()\s*=?\s*["']?(https?:)?//""", re.I)


def tracked(pattern):
    out = subprocess.run(["git", "ls-files", pattern], cwd=ROOT, capture_output=True, text=True, check=True)
    return [ROOT / p for p in out.stdout.split()]


class OfflineTest(unittest.TestCase):
    def test_pages_load_nothing_remote(self):
        pages = tracked("*.html")
        self.assertGreaterEqual(len(pages), 9)
        for page in pages:
            with self.subTest(page=page.relative_to(ROOT)):
                hits = [m.group(0) for m in REMOTE.finditer(page.read_text(encoding="utf-8"))]
                self.assertEqual(hits, [], "page loads a remote asset")

    def test_pages_with_web_fonts_link_the_vendored_css(self):
        for page in tracked("*.html"):
            text = page.read_text(encoding="utf-8")
            if "fonts/fonts.css" in text:
                with self.subTest(page=page.relative_to(ROOT)):
                    self.assertIn('<link href="fonts/fonts.css" rel="stylesheet">', text)

    def test_vendored_fonts_are_complete_and_licensed(self):
        css = (FONTS / "fonts.css").read_text(encoding="utf-8")
        urls = re.findall(r"url\(([^)]+)\)", css)
        self.assertGreater(len(urls), 10)
        for u in urls:
            with self.subTest(url=u):
                self.assertFalse(u.startswith(("http:", "https:", "//")))
                self.assertTrue((FONTS / u).is_file(), f"fonts.css points at a missing file {u}")
        families = [d for d in FONTS.iterdir() if d.is_dir()]
        for d in families:
            with self.subTest(family=d.name):
                self.assertIn("SIL Open Font License", (d / "OFL.txt").read_text(encoding="utf-8"))
        used = {u.split("/")[0] for u in urls}
        self.assertEqual(used, {d.name for d in families}, "a family folder isn't referenced by fonts.css")

    def test_fonts_css_is_only_font_face_rules(self):
        # Biome skips this generated file, so check it parses: a stray "*/" inside a comment would make
        # the browser drop the next @font-face rule without a word.
        css = (FONTS / "fonts.css").read_text(encoding="utf-8")
        body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        self.assertRegex(body, r"^(\s*@font-face\s*\{[^{}]*\})+\s*$")
        self.assertEqual(body.count("@font-face"), len(re.findall(r"url\(", css)))

    def test_one_render_py_per_skill(self):
        copies = sorted(str(p.relative_to(ROOT)) for p in tracked("*render.py"))
        self.assertEqual(copies, ["skills/video-basic/scripts/render.py", "skills/video-pro/scripts/render.py"])

    def test_job_key_tracks_the_script(self):
        tmp = ROOT / "tests" / "fixtures" / "broken"
        page = tmp / "beats.json"  # any file works as the "page"; beats.json beside it is the same file here
        a = parallel.job_key(page, 1920, 1080, 30, 300)
        self.assertEqual(a, parallel.job_key(page, 1920, 1080, 30, 300))
        self.assertNotEqual(a, parallel.job_key(page, 1920, 1080, 60, 300))
        self.assertNotEqual(a, parallel.job_key(page, 1280, 720, 30, 300))
        self.assertNotEqual(a, parallel.job_key(page, 1920, 1080, 30, 301))


if __name__ == "__main__":
    unittest.main()
