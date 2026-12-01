"""beats.json: every template's script passes the shared validator, and a broken one fails it.

Run from the repo root: python -m unittest discover -s tests
"""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASIC = ROOT / "skills" / "video-basic" / "scripts"
PRO = ROOT / "skills" / "video-pro" / "scripts"
VOICE = ROOT / "skills" / "video-voice" / "scripts"
sys.path.insert(0, str(BASIC))
import beats  # noqa: E402

BROKEN = Path(__file__).resolve().parent / "fixtures" / "broken" / "beats.json"


def tracked_beats():
    out = subprocess.run(["git", "ls-files", "*beats.json"], cwd=ROOT, capture_output=True, text=True, check=True)
    return [ROOT / p for p in out.stdout.split() if not p.startswith("tests/")]


class BeatsTest(unittest.TestCase):
    def test_every_template_has_beats_json(self):
        pages = sorted((ROOT / "skills").glob("*/templates/**/index.html"))
        self.assertTrue(pages)
        for page in pages:
            with self.subTest(page=page.relative_to(ROOT)):
                self.assertTrue((page.parent / "beats.json").is_file(), "template has no beats.json")
                self.assertIn('src="beats.js"', page.read_text(encoding="utf-8"))

    def test_shipped_beats_are_valid(self):
        files = tracked_beats()
        self.assertGreaterEqual(len(files), 9)
        for f in files:
            with self.subTest(file=f.relative_to(ROOT)):
                beats.load(f)

    def test_broken_beats_fail_with_clear_errors(self):
        with self.assertRaises(beats.BeatsError) as cm:
            beats.load(BROKEN)
        msg = "\n".join(cm.exception.problems)
        for needle in (
            "$.beats[0].vo: expected string",
            "$.beats[2]: missing required 'id'",
            "$.beats[2].start: expected number",
            "$.beats[2].mode: 'pip' is not one of",
            "the first beat must start at 0",
            "id 'b1' is already used",
            "end 2 must be after start 3",
            "overlap or out of order",
        ):
            self.assertIn(needle, msg)

    def test_gap_is_an_error(self):
        data = {"beats": [{"id": "a", "start": 0, "end": 2}, {"id": "b", "start": 2.5, "end": 4}]}
        self.assertTrue(any("(gap)" in p for p in beats.problems(data)))

    def test_required_keys(self):
        with self.assertRaises(beats.BeatsError) as cm:
            beats.load(ROOT / "skills" / "video-basic" / "templates" / "ledger" / "beats.json", require=("fps",))
        self.assertIn("missing required 'fps'", "\n".join(cm.exception.problems))

    def test_cli_exit_codes(self):
        run = lambda p: subprocess.run([sys.executable, str(BASIC / "render.py"), "validate", str(p)],  # noqa: E731
                                       capture_output=True, text=True)
        self.assertEqual(run(ROOT / "skills" / "video-pro" / "templates" / "beats.json").returncode, 0)
        bad = run(BROKEN)
        self.assertEqual(bad.returncode, 1)
        self.assertIn("problem(s)", bad.stderr)

    def test_skill_copies_match(self):
        for name in ("beats.py", "beats.schema.json"):
            with self.subTest(file=name):
                for other, label in ((PRO, "video-pro"), (VOICE, "video-voice")):
                    self.assertEqual((BASIC / name).read_bytes(), (other / name).read_bytes(),
                                     f"skills/{label}/scripts/{name} must be a copy of the video-basic one")


if __name__ == "__main__":
    unittest.main()
