"""The review page: review.py writes one offline, self-contained HTML file whose data matches the
project, whose instruction names the file to edit and re-renders and re-checks both sizes, and which
makes no network request.

The browser tests need Playwright and Chrome (CI has them); they are skipped without.
Run from the repo root: python -m unittest discover -s tests
"""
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
import review  # noqa: E402

try:
    import playwright  # noqa: F401
    HAVE_BROWSER = True
except ImportError:
    HAVE_BROWSER = False


class Pieces(unittest.TestCase):
    def test_label_uses_the_templates_own_fields(self):
        self.assertEqual(review.label({"type": "card", "kicker": "The loop", "title": "One *worktree* per issue."}),
                         ("The loop", "One worktree per issue."))
        self.assertEqual(review.label({"type": "title"}), ("title", ""))

    def test_fonts_are_inlined_as_data_urls(self):
        css = review.fonts_css()
        self.assertIn("font-family:'Archivo'", css)
        self.assertIn("font-family:'IBM Plex Mono'", css)
        self.assertNotIn("url(fonts/", css)
        self.assertEqual(re.findall(r"url\((?!data:)", css), [])

    def test_find_videos_tells_the_vertical_render_by_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "out").mkdir()
            for n in ("a.mp4", "a-9x16.mp4", "a.tmp.mp4"):
                (tmp / "out" / n).write_bytes(b"")
            found = review.find_videos(tmp / "index.html", [])
            self.assertEqual({k: v.name for k, v in found.items()}, {"16:9": "a.mp4", "9:16": "a-9x16.mp4"})

    def test_find_videos_rejects_a_bad_ratio(self):
        with self.assertRaises(SystemExit):
            review.find_videos(Path("index.html"), ["4:3=x.mp4"])


@unittest.skipUnless(HAVE_BROWSER, "needs playwright")
class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        tmp = Path(cls.tmp)
        for f in SCRIPTS.iterdir():
            if f.is_file():
                shutil.copy(f, tmp)
        shutil.copytree(SCRIPTS / "fonts", tmp / "fonts")
        for f in (TEMPLATES / "prompt").glob("*"):
            if f.is_file():
                shutil.copy(f, tmp)
        data = json.loads((tmp / "beats.json").read_text())
        for b in data["beats"]:
            b.setdefault("vo", "Two agents review it. You merge.")
        (tmp / "beats.json").write_text(json.dumps(data))
        res = subprocess.run([sys.executable, str(tmp / "render.py"), "review", str(tmp / "index.html"), "--no-check"],
                             capture_output=True, text=True, cwd=tmp)
        assert res.returncode == 0, res.stderr
        cls.page = tmp / "review.html"
        cls.beats = data["beats"]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_page_is_offline(self):
        html = self.page.read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"(?:src|href)=[\"']https?://", html), [])
        self.assertNotIn("@import", html)
        self.assertNotIn("<link", html)

    def test_page_builds_the_instruction_with_no_console_errors(self):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            from parallel import launch
            b = launch(p)
            pg = b.new_page(viewport={"width": 1440, "height": 900})
            errors, requests = [], []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("request", lambda r: requests.append(r.url))
            pg.goto(self.page.as_uri())
            pg.wait_for_selector(".clip.beat")
            self.assertEqual(len(pg.query_selector_all(".clip.beat")), len(self.beats))
            self.assertTrue(pg.is_disabled("[data-act=copy]"), "nothing to copy before a change is added")
            pg.click(".clip.beat[data-beat='1']")
            pg.fill("#note", "end 1 s earlier")
            pg.click("[data-act=add]")
            text = pg.inner_text("#instr")
            self.assertIn("Edit beats.json:", text)
            self.assertIn("beats[1] (B2,", text)
            self.assertIn("end 1 s earlier", text)
            self.assertRegex(text, r"--size 1080x1920 video")  # both sizes re-render...
            self.assertRegex(text, r"--size 1080x1920 check")  # ...and re-check
            self.assertEqual(len(re.findall(r"\bvideo index\.html|\bcheck index\.html", text)), 4)  # two renders and two checks
            pg.click("[data-chgrm='0']")
            self.assertTrue(pg.is_disabled("[data-act=copy]"))
            pg.click("[data-view=both]")
            self.assertEqual(len(pg.query_selector_all(".frame")), 2)
            pg.emulate_media(color_scheme="light")
            self.assertEqual(pg.evaluate("getComputedStyle(document.body).backgroundColor"), "rgb(244, 245, 249)")
            pg.emulate_media(color_scheme="dark")
            self.assertEqual(pg.evaluate("getComputedStyle(document.body).backgroundColor"), "rgb(10, 14, 22)")  # dark is the base; light only on an OS light preference
            b.close()
        self.assertEqual(errors, [])
        self.assertEqual([u for u in requests if not u.startswith(("file:", "data:"))], [])


if __name__ == "__main__":
    unittest.main()
