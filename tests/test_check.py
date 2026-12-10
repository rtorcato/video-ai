"""render.py check: position rules (outside-canvas, safe-zone) ignore an element that is only out of place
mid-transition, like a label sliding in at a beat start, and still fail one that stays out of place.

Needs Playwright and Chrome (CI has them); skipped without.
Run from the repo root: python -m unittest discover -s tests
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RENDER = ROOT / "skills" / "video-basic" / "scripts" / "render.py"
PAGE = ROOT / "tests" / "fixtures" / "check" / "slide_in.html"

try:
    import playwright  # noqa: F401
    HAVE_BROWSER = True
except ImportError:
    HAVE_BROWSER = False


def check(*times):
    res = subprocess.run([sys.executable, str(RENDER), "check", str(PAGE), *times], cwd=ROOT, capture_output=True, text=True)
    return res.returncode, json.loads(res.stdout)


@unittest.skipUnless(HAVE_BROWSER, "needs playwright")
class SlideIn(unittest.TestCase):
    def test_label_sliding_in_at_beat_start_is_not_flagged(self):
        code, report = check("1.0")
        flagged = {i["element"] for f in report["frames"] for i in f["issues"] if i["check"] == "outside-canvas"}
        self.assertNotIn("div#slide", flagged)

    def test_label_that_stays_off_canvas_still_fails(self):
        code, report = check("1.0", "3.0")
        self.assertNotEqual(code, 0)
        for f in report["frames"]:
            flagged = {i["element"] for i in f["issues"] if i["check"] == "outside-canvas"}
            self.assertEqual(flagged, {"div#stuck"}, f"t={f['t']}")

    def test_label_off_canvas_before_it_moves_is_still_seen_when_parked(self):
        # at t=0.2 the label sits still off the left edge and is still there at 0.7: a real failure
        _, report = check("0.2")
        flagged = {i["element"] for f in report["frames"] for i in f["issues"] if i["check"] == "outside-canvas"}
        self.assertIn("div#slide", flagged)


if __name__ == "__main__":
    unittest.main()
