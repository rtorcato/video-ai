"""The generated-files example: its manifest passes `clips.py check`, and beats.json carries the same entries."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "video-basic" / "scripts"))
import clips  # noqa: E402

EXAMPLE = ROOT / "examples" / "generated-clips"


class GeneratedClipsExample(unittest.TestCase):
    def setUp(self):
        self.manifest = clips.load(EXAMPLE / "clips.json")
        self.overlay = json.loads((EXAMPLE / "beats.json").read_text(encoding="utf-8"))["overlayStyle"]

    def test_manifest_passes_check(self):
        problems, warnings = clips.check(self.manifest, EXAMPLE)
        self.assertEqual((problems, warnings), ([], []))
        self.assertEqual({c["source"] for c in self.manifest["clips"]}, {"generated"})

    def test_page_shows_what_the_manifest_lists(self):
        self.assertEqual(self.overlay["clips"], self.manifest["clips"])
        shown = {s["clip"]: s["image"] for s in self.overlay["segments"]}
        self.assertEqual(shown, {c["id"]: c["file"] for c in self.manifest["clips"]})


if __name__ == "__main__":
    unittest.main()
