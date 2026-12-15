"""video-pro's make_fcpxml.py: the Resolve timeline stays as it was, --capcut points at PNG-in-MOV files with
alpha, the package path is normalized, and the timeline lands in the package path when it exists here.

The --capcut tests need ffmpeg and ffprobe (CI has both); they are skipped without them.
Run from the repo root: python -m unittest discover -s tests
"""
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "video-pro" / "scripts"
BEATS = ROOT / "skills" / "video-pro" / "templates" / "beats.json"
TIMELINE = "torcato-dev-showcase"  # <project>-<kind> of the starter beats.json
HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def png(path, w=4, h=4):
    """Write a tiny RGBA PNG (half transparent) without any imaging library."""
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))
    rows = b"".join(b"\x00" + bytes([255, 0, 0, 128]) * w for _ in range(h))
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


class Fcpxml(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.local = self.tmp / "local"  # the package on this machine: scripts/ lives inside it
        scripts = self.local / "scripts"
        scripts.mkdir(parents=True)
        for f in ("make_fcpxml.py", "beats.py", "beats.schema.json"):
            shutil.copy(SCRIPTS / f, scripts / f)
        shutil.copy(BEATS, scripts / "beats.json")
        self.script = scripts / "make_fcpxml.py"

    def run_script(self, *args, check=True):
        return subprocess.run([sys.executable, str(self.script), *map(str, args)],
                              capture_output=True, text=True, check=check)

    def make_frames(self):
        """Create a 3-frame PNG sequence for every frame-0001 path the Resolve timeline points at."""
        self.run_script(self.local)
        timeline = self.local / f"{TIMELINE}.fcpxml"
        for src in sorted(set(re.findall(r'src="file://([^"]+_0001\.png)"', timeline.read_text()))):
            rel = Path(src).relative_to(self.local)
            for n in (1, 2, 3):
                png(self.local / rel.with_name(rel.name.replace("_0001", f"_{n:04d}")))
        timeline.unlink()

    def test_resolve_output_is_unchanged(self):
        proc = self.run_script(self.local)
        out = self.local / f"{TIMELINE}.fcpxml"
        self.assertIn(f"wrote {out}", proc.stdout)
        xml = out.read_text()
        self.assertIn("_0001.png", xml)
        self.assertNotIn(".mov", xml)
        self.assertFalse(list(self.local.glob("*-capcut.fcpxml")))
        self.assertIn(f"file://{self.local}/media/camera/a-roll-placeholder.mp4", xml)
        self.assertIn('width="1920" height="1080"', xml)

    def test_dotdot_is_normalized(self):
        (self.local / "source").mkdir()
        proc = subprocess.run([sys.executable, str(self.script), ".."], cwd=self.local / "source",
                              capture_output=True, text=True, check=True)
        xml = (self.local / f"{TIMELINE}.fcpxml").read_text()
        self.assertIn("wrote", proc.stdout)
        self.assertNotIn("..", xml)
        self.assertIn(f"file://{self.local}/media/camera/a-roll-placeholder.mp4", xml)

    def test_timeline_lands_in_package_path_when_it_exists(self):
        package = self.tmp / "editing-machine"
        package.mkdir()
        self.run_script(package)
        self.assertTrue((package / f"{TIMELINE}.fcpxml").is_file())
        self.assertFalse((self.local / f"{TIMELINE}.fcpxml").exists())
        self.assertIn(f"file://{package}/media/", (package / f"{TIMELINE}.fcpxml").read_text())

    def test_timeline_falls_back_to_local_package_when_path_is_missing(self):
        missing = self.tmp / "not" / "on" / "this" / "machine"
        self.run_script(missing)
        self.assertTrue((self.local / f"{TIMELINE}.fcpxml").is_file())
        self.assertFalse(missing.exists())
        self.assertIn(f"file://{missing}/media/", (self.local / f"{TIMELINE}.fcpxml").read_text())

    def test_capcut_without_frames_fails_clearly(self):
        if not HAVE_FFMPEG:
            self.skipTest("needs ffmpeg")
        proc = self.run_script("--capcut", self.local, check=False)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--capcut: no PNG frames", proc.stderr)

    @unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg and ffprobe")
    def test_capcut_points_at_mov_files_with_alpha(self):
        self.make_frames()
        proc = self.run_script("--capcut", self.local)
        out = self.local / f"{TIMELINE}-capcut.fcpxml"
        self.assertIn(f"wrote {out}", proc.stdout)
        self.assertFalse((self.local / f"{TIMELINE}.fcpxml").exists())
        capcut = out.read_text()
        self.assertNotIn(".png", capcut)
        movs = sorted(set(re.findall(r'src="file://([^"]+\.mov)"', capcut)))
        self.assertTrue(movs)
        for mov in movs:
            self.assertTrue(Path(mov).is_file(), mov)
            probe = subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name,pix_fmt",
                 "-of", "csv=p=0", mov], capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(probe, "png,rgba", mov)
        # Window-beat graphics and captions both move to .mov; full-frame graphics stay .mp4.
        self.assertTrue(any("/media/graphics/" in m for m in movs))
        self.assertTrue(any("/media/captions/" in m for m in movs))
        self.assertIn("/media/graphics/b2-the-loop.mp4", capcut)

    @unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg and ffprobe")
    def test_capcut_writes_into_package_path_when_it_exists(self):
        self.make_frames()
        package = self.tmp / "editing-machine"
        package.mkdir()
        self.run_script("--capcut", package)
        self.assertTrue((package / f"{TIMELINE}-capcut.fcpxml").is_file())
        self.assertFalse((self.local / f"{TIMELINE}-capcut.fcpxml").exists())
        # The .mov files are rendered in the local package; the timeline points at the editing-machine path.
        self.assertIn(f"file://{package}/media/", (package / f"{TIMELINE}-capcut.fcpxml").read_text())


if __name__ == "__main__":
    unittest.main()
