"""render.py compose puts a recorded take into the page's camera box, follows the box as it moves,
cuts its rounded corners, hides it where the box is gone, and keeps the take's audio.

Needs ffmpeg and Playwright's Chromium (CI has both); skipped without them.
Run from the repo root: python -m unittest discover -s tests
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RENDER = ROOT / "skills" / "video-basic" / "scripts" / "render.py"
FIXTURE = ROOT / "tests" / "fixtures" / "compose" / "index.html"
W, H = 960, 540  # half the 1920x1080 stage
S = W / 1920

try:
    import playwright  # noqa: F401
    HAVE_TOOLS = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
except ImportError:
    HAVE_TOOLS = False


def run(*cmd):
    subprocess.run([str(c) for c in cmd], check=True)


def pixel(video, t, x, y):
    """(r, g, b) at stage point (x, y) of the frame at t seconds."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t}", "-i", str(video), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    i = (int(y * S) * W + int(x * S)) * 3
    return tuple(raw[i:i + 3])


def red(p):
    return p[0] > 180 and p[1] < 80 and p[2] < 80


@unittest.skipUnless(HAVE_TOOLS, "needs ffmpeg and playwright")
class ComposeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="compose_test_"))
        shutil.copy(FIXTURE, cls.tmp / "index.html")
        cls.page = cls.tmp / "index.html"
        cls.render = cls.tmp / "render.mp4"
        cls.take = cls.tmp / "take.mp4"
        run(sys.executable, RENDER, "--offline", "--size", f"{W}x{H}", "--jobs", "1", "video", cls.page, cls.render)
        # A solid red take with a 440 Hz tone, longer than the render.
        run("ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=red:s=320x240:r=30:d=3",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", cls.take)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def compose(self, name, *extra):
        out = self.tmp / name
        run(sys.executable, RENDER, "--offline", "compose", self.page, self.render, self.take, out, *extra)
        return out

    def probe(self, out, entries):
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", entries, "-of", "csv=p=0", str(out)],
                              capture_output=True, text=True, check=True).stdout
        # Newer ffprobe adds an empty side-data field to video rows ("video,"), so drop trailing commas.
        return [line.rstrip(",") for line in out.split() if line.rstrip(",")]

    def test_take_fills_the_box_with_its_audio(self):
        out = self.compose("out.mp4")
        self.assertEqual(self.probe(out, "stream=codec_type"), ["video", "audio"])
        self.assertAlmostEqual(float(self.probe(out, "format=duration")[0]), 2.0, delta=0.1)
        self.assertEqual(self.probe(out, "stream=width,height")[0], f"{W},{H}")
        # Resting box (t=1.0): inner rect is 104..704 x 104..504 on the stage.
        self.assertTrue(red(pixel(out, 1.0, 400, 300)), "take not in the box")
        self.assertFalse(red(pixel(out, 1.0, 900, 300)), "take spills outside the box")
        self.assertFalse(red(pixel(out, 1.0, 110, 110)), "rounded corner not cut")
        # Sliding box (t=0.2): translateX(-400), so the box spans -296..304 on the stage.
        self.assertTrue(red(pixel(out, 0.2, 150, 300)), "take doesn't follow the moving box")
        self.assertFalse(red(pixel(out, 0.2, 500, 300)), "take left behind at the resting place")
        # Box hidden (t=1.7): no take.
        self.assertFalse(red(pixel(out, 1.7, 400, 300)), "take shown with no box")
        loud = subprocess.run(["ffmpeg", "-v", "info", "-i", str(out), "-af", "volumedetect", "-f", "null", "-"],
                              capture_output=True, text=True).stderr
        mean = float(loud.split("mean_volume:")[1].split("dB")[0])
        self.assertGreater(mean, -40, "the take's audio is missing or silent")

    def test_offset_starts_the_take_later(self):
        out = self.compose("late.mp4", "--offset", "0.8")
        self.assertFalse(red(pixel(out, 0.6, 400, 300)), "take shown before its offset")
        self.assertTrue(red(pixel(out, 1.0, 400, 300)), "take missing after its offset")
        self.assertAlmostEqual(float(self.probe(out, "format=duration")[0]), 2.0, delta=0.1)

    def test_missing_box_fails_clearly(self):
        r = subprocess.run([sys.executable, str(RENDER), "--offline", "compose", str(self.page), str(self.render),
                            str(self.take), str(self.tmp / "x.mp4"), "--box", ".nope"], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("No visible '.nope'", r.stderr)


if __name__ == "__main__":
    unittest.main()
