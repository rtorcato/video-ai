"""Colour grading: grade.py validates grades and LUTs, builds the filter graph, grades a clip with ffmpeg
and flags clipped highlights and crushed blacks. The ffmpeg tests are skipped without ffmpeg.

Run from the repo root: python -m unittest discover -s tests
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "video-basic" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import grade  # noqa: E402

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def write_cube(path, n=5, invert=False):
    rows = [f'TITLE "t"', f"LUT_3D_SIZE {n}"]
    for b in range(n):
        for g in range(n):
            for r in range(n):
                v = [r / (n - 1), g / (n - 1), b / (n - 1)]
                rows.append(" ".join(f"{(1 - x) if invert else x:.5f}" for x in v))
    Path(path).write_text("\n".join(rows) + "\n")


class ResolveTests(unittest.TestCase):
    def test_neutral_and_empty_do_nothing(self):
        self.assertIsNone(grade.resolve(None, "."))
        self.assertIsNone(grade.resolve({"look": "neutral"}, "."))
        self.assertIsNone(grade.resolve({"contrast": 1, "strength": 1}, "."))

    def test_look_is_overridden_by_fields(self):
        g = grade.resolve({"look": "warm", "warmth": 0.9}, ".")
        self.assertEqual(g["warmth"], 0.9)
        self.assertEqual(g["strength"], 1)

    def test_rejects_bad_fields(self):
        for bad in ({"look": "sepia"}, {"contrast": 9}, {"nope": 1}, {"warmth": "hot"}):
            with self.assertRaises(SystemExit):
                grade.resolve(bad, ".")

    def test_lut_must_be_a_local_valid_cube(self):
        with tempfile.TemporaryDirectory() as d:
            good, short = Path(d) / "a.cube", Path(d) / "b.cube"
            write_cube(good)
            short.write_text("LUT_3D_SIZE 5\n0 0 0\n")
            self.assertTrue(grade.resolve({"lut": "a.cube"}, d)["lut"].endswith("a.cube"))
            for lut in ("b.cube", "missing.cube", "http://example.com/a.cube"):
                with self.assertRaises(SystemExit):
                    grade.resolve({"lut": lut}, d)


class SegmentTests(unittest.TestCase):
    def test_beat_grade_replaces_top_and_equal_neighbours_merge(self):
        cfg = {"grade": {"look": "warm"}, "beats": [
            {"id": "a", "start": 0, "end": 2}, {"id": "b", "start": 2, "end": 4},
            {"id": "c", "start": 4, "end": 6, "grade": {"look": "neutral"}},
            {"id": "d", "start": 6, "end": 8, "grade": {"look": "cool"}}]}
        segs = grade.segments(cfg, ".", 8)
        self.assertEqual([(s, e) for s, e, _ in segs], [(0, 4), (6, 8)])
        self.assertGreater(segs[0][2]["warmth"], 0)
        self.assertLess(segs[1][2]["warmth"], 0)

    def test_partial_strength_blends(self):
        g = grade.resolve({"look": "warm", "strength": 0.5}, ".")
        fc, last = grade.graph([(0, 3, g)], False)
        self.assertIn("blend=", fc)
        self.assertIn("enable='gte(t,0)*lt(t,3)'", fc)
        self.assertEqual(last, "v0")


@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
class FfmpegTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp())
        cls.src = cls.dir / "in.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=15:d=4",
                        "-f", "lavfi", "-i", "sine=d=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        str(cls.src)], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def run_grade(self, out, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / "grade.py"), "apply", str(self.src), str(self.dir / out), *args],
                              capture_output=True, text=True)

    def test_lut_and_look_keep_audio_and_duration(self):
        write_cube(self.dir / "inv.cube", invert=True)
        r = self.run_grade("lut.mp4", "--lut", str(self.dir / "inv.cube"), "--look", "warm", "--strength", "0.5")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0",
                              str(self.dir / "lut.mp4")], capture_output=True, text=True).stdout.split()
        self.assertEqual(sorted(out), ["audio", "video"])
        self.assertAlmostEqual(grade.probe_duration(self.dir / "lut.mp4"), 4, delta=0.2)

    def test_per_beat_grade_only_changes_its_beat(self):
        beats = self.dir / "beats.json"
        beats.write_text('{"beats":[{"id":"a","start":0,"end":2},{"id":"b","start":2,"end":4,"grade":{"exposure":1.5,"contrast":1.5}}]}')
        r = self.run_grade("beat.mp4", "--beats", str(beats))
        self.assertEqual(r.returncode, 0, r.stderr)
        same = grade.frame_stats(self.dir / "beat.mp4", 1.0), grade.frame_stats(self.src, 1.0)
        hot = grade.frame_stats(self.dir / "beat.mp4", 3.0), grade.frame_stats(self.src, 3.0)
        self.assertAlmostEqual(same[0][0], same[1][0], delta=0.01)
        self.assertGreater(hot[0][0], hot[1][0] + 0.02)

    def test_check_flags_a_grade_that_clips_and_crushes(self):
        r = self.run_grade("hard.mp4", "--exposure", "2", "--contrast", "2")
        self.assertIn("warning", r.stderr)
        ok, rows = grade.check(self.dir / "hard.mp4", self.src)
        self.assertFalse(ok)
        ok, _ = grade.check(self.src, self.src)
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()
