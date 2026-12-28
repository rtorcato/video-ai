"""clips.json: the shape, the licence gate, the file checks, and frame-accurate cached trims.

The trim tests need ffmpeg and ffprobe (CI has them) and skip without. No network is used.
Run from the repo root: python -m unittest discover -s tests
"""
import copy
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "video-basic" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import clips  # noqa: E402

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))

CLIP = {"id": "hall", "file": "clips/hall.mp4", "in": 2.0, "out": 7.5, "source": "local", "licence": "own"}


def manifest(**over):
    return {"version": 1, "clips": [{**CLIP, **over}]}


def make_source(path, seconds=10, audio=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=duration={seconds}:size=640x480:rate=25"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=duration={seconds}"]
    subprocess.run([*cmd, "-pix_fmt", "yuv420p", str(path)], check=True)


def probe(path, *entries, count=False):
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=" + ",".join(entries),
           "-of", "json", str(path)]
    if count:
        cmd.insert(1, "-count_frames")
    return json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)["streams"][0]


class Shape(unittest.TestCase):
    def load(self, data):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "clips.json"
            p.write_text(json.dumps(data))
            return clips.load(p)

    def test_valid(self):
        self.assertEqual(self.load(manifest())["clips"][0]["id"], "hall")

    def test_every_documented_licence_and_source_loads(self):
        for lic in ("own", "Pexels", "Pixabay", "CC0", "PD", "US-Gov", "CC-BY-4.0", "CC-BY-SA-3.0", "CC-BY-2", "fair-use-claim", "unknown"):
            self.load(manifest(licence=lic))
        for src in ("local", "pexels", "pixabay", "wikimedia", "archive", "nasa", "url"):
            self.load(manifest(source=src))

    def test_bad_values_list_every_problem(self):
        with self.assertRaises(clips.ClipsError) as cm:
            self.load(manifest(licence="CC-BY", source="vimeo", out=0, id="bad id"))
        text = str(cm.exception)
        for part in ("clips[0].licence", "clips[0].source", "clips[0].out", "clips[0].id"):
            self.assertIn(part, text)

    def test_trailing_newline_cannot_bypass_the_licence_gate(self):
        # `$` in a schema pattern matches before a trailing newline, so 'unknown\n' used to load
        # and then pass the == 'unknown' render gate.
        for field, value in (("licence", "unknown\n"), ("id", "hall\n"), ("sha256", "\n"), ("file", "clips/hall.mp4\n")):
            with self.assertRaises(clips.ClipsError, msg=field):
                self.load(manifest(**{field: value}))

    def test_missing_required_and_duplicate_ids(self):
        with self.assertRaises(clips.ClipsError) as cm:
            self.load({"version": 1, "clips": [{"id": "a"}]})
        self.assertIn("missing required 'licence'", str(cm.exception))
        with self.assertRaises(clips.ClipsError) as cm:
            self.load({"version": 1, "clips": [CLIP, CLIP]})
        self.assertIn("already used", str(cm.exception))

    def test_not_json_and_missing_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "clips.json"
            with self.assertRaises(clips.ClipsError):
                clips.load(p)
            p.write_text("{")
            with self.assertRaises(clips.ClipsError):
                clips.load(p)


class Generated(unittest.TestCase):
    """source 'generated': the tool must be named. No real media needed."""

    def problems(self, **over):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "clips").mkdir()
            (d / "clips" / "hall.mp4").write_bytes(b"not a video")
            (d / "clips.json").write_text(json.dumps(manifest(source="generated", **over)))
            return clips.check(clips.load(d / "clips.json"), d)[0]

    def test_a_named_tool_passes_with_or_without_the_other_fields(self):
        self.assertEqual(self.problems(tool="Google Flow"), [])
        self.assertEqual(self.problems(tool="Google Flow", model="Omni Flash", prompt="slow push in\nat dawn",
                                       credits_spent=30, realistic=False), [])

    def test_no_tool_is_refused(self):
        for over in ({}, {"tool": ""}, {"tool": "   "}):
            self.assertTrue(any("tool is empty" in p for p in self.problems(**over)), over)

    def test_the_licence_gate_still_applies(self):
        self.assertTrue(any("'unknown'" in p for p in self.problems(tool="Google Flow", licence="unknown")))

    def test_bad_types_are_refused(self):
        for over in ({"tool": 3}, {"tool": "a\nb"}, {"model": "a\x1bb"}, {"credits_spent": -1},
                     {"credits_spent": "30"}, {"realistic": "no"}):
            with self.assertRaises(clips.ClipsError, msg=over):
                self.problems(**{"tool": "x", **over})

    def test_other_sources_need_no_tool(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "clips").mkdir()
            (d / "clips" / "hall.mp4").write_bytes(b"not a video")
            self.assertEqual(clips.check(manifest(), d)[0], [])


@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg and ffprobe")
class Stills(unittest.TestCase):
    """An image is a clip that shows for out - in seconds."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        (self.dir / "clips").mkdir()

    def still(self, name):
        src = self.dir / "src" / ("s" + Path(name).suffix.lower())
        src.parent.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:size=640x480", "-frames:v", "1",
                        str(src)], check=True)
        shutil.copy(src, self.dir / "clips" / name)
        return {**CLIP, "file": f"clips/{name}", "in": 0, "out": 4, "source": "generated", "tool": "ChatGPT"}

    def check_trim(self, name):
        c = self.still(name)
        self.assertEqual(clips.check({"version": 1, "clips": [c]}, self.dir), ([], []), name)
        out = clips.trim({**c, "keep_audio": True}, self.dir, 640, 360, 25)
        v = probe(out, "width", "height", "r_frame_rate", "nb_read_frames", count=True)
        self.assertEqual((v["width"], v["height"], v["r_frame_rate"], int(v["nb_read_frames"])), (640, 360, "25/1", 100), name)
        # the picture itself, not a black or garbled frame
        self.assert_ends_red(out, name)

    def assert_ends_red(self, video, what):
        px = subprocess.run(["ffmpeg", "-v", "error", "-sseof", "-0.2", "-i", str(video), "-frames:v", "1",
                             "-vf", "scale=1:1,format=rgb24", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        self.assertTrue(px[0] > 200 and px[1] < 60 and px[2] < 60, (what, tuple(px)))

    def trim_cli(self, name):
        """`clips.py trim` on a 4 s still, with a time limit: a loop that never ends fails instead of hanging."""
        (self.dir / "clips.json").write_text(json.dumps(manifest(file=f"clips/{name}", **{"in": 0, "out": 4})))
        cmd = [sys.executable, str(SCRIPTS / "clips.py"), "trim", str(self.dir / "clips.json"), "--size", "320x180"]
        # its own process group, so the time limit stops the ffmpeg it started too
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            out, err = p.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            self.fail(f"trim of {name} did not end")
        return subprocess.CompletedProcess(cmd, p.returncode, out, err)

    def test_png_and_jpeg_stills_check_and_trim(self):
        for name in ("shot.png", "shot.jpg", "shot.JPEG"):
            self.check_trim(name)

    def test_a_percent_in_the_name_is_not_a_frame_number(self):
        self.check_trim("take%03d.png")

    def test_the_format_comes_from_the_content_not_the_name(self):
        for name, real in (("shot.png", "jpg"), ("shot.jpg", "png")):
            self.still(name)
            self.still(f"real.{real}")
            shutil.copy(self.dir / "clips" / f"real.{real}", self.dir / "clips" / name)
            r = self.trim_cli(name)
            self.assertEqual(r.returncode, 0, (name, r.stderr[-300:]))
            frames = probe(r.stdout.strip(), "nb_read_frames", count=True)["nb_read_frames"]
            self.assertEqual(int(frames), 120, name)

    def test_a_second_image_in_a_jpeg_does_not_take_over(self):
        # a phone's HDR JPEG: the picture, then a smaller grey one (the gain map) appended to the same file
        self.still("shot.jpg")
        extra = self.dir / "src" / "gain.jpg"
        for size, pix in (("320x240", "gray"), ("640x480", "gray"), ("1280x960", "yuvj420p")):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=white:size={size}",
                            "-frames:v", "1", "-pix_fmt", pix, str(extra)], check=True)
            both = (self.dir / "src" / "s.jpg").read_bytes() + extra.read_bytes()
            (self.dir / "clips" / "shot.jpg").write_bytes(both)
            r = self.trim_cli("shot.jpg")
            self.assertEqual(r.returncode, 0, (size, pix, r.stderr[-300:]))
            self.assert_ends_red(r.stdout.strip(), (size, pix))

    def test_a_still_ffmpeg_cannot_decode_fails_and_does_not_hang(self):
        self.still("good.png")
        self.still("good.jpg")
        png_ = (self.dir / "clips" / "good.png").read_bytes()
        jpg = (self.dir / "clips" / "good.jpg").read_bytes()
        bad = {"text.png": b"not an image\n" * 50, "empty.png": b"", "cut.png": png_[:len(png_) // 2],
               "cut.jpg": jpg[:len(jpg) // 2], "header.jpg": jpg[:3]}
        for name, data in bad.items():
            (self.dir / "clips" / name).write_bytes(data)
            r = self.trim_cli(name)
            self.assertNotEqual(r.returncode, 0, name)
            self.assertIn("ffmpeg failed trimming", r.stderr, name)
            self.assertEqual(list((self.dir / "clips" / ".cache").glob("*.mp4")), [], name)

    def test_a_missing_still_is_refused(self):
        problems, _ = clips.check(manifest(file="clips/nope.png"), self.dir)
        self.assertTrue(any("file not found" in p for p in problems))


class Gate(unittest.TestCase):
    """Rules that need no real video: the file only has to exist (ffprobe can't read it, so the range check is skipped)."""

    def run_check(self, allow=False, **over):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        (d / "clips").mkdir()
        (d / "clips" / "hall.mp4").write_bytes(b"not a video")
        return clips.check(manifest(**over), d, allow)

    def test_unknown_licence_is_refused(self):
        problems, _ = self.run_check(licence="unknown")
        self.assertTrue(any("'unknown'" in p for p in problems))

    def test_sharealike_needs_the_flag(self):
        problems, _ = self.run_check(licence="CC-BY-SA-4.0")
        self.assertTrue(any("share-alike" in p for p in problems))
        self.assertEqual(self.run_check(True, licence="CC-BY-SA-4.0")[0], [])

    def test_fair_use_claim_and_own_pass(self):
        self.assertEqual(self.run_check(licence="fair-use-claim")[0], [])
        self.assertEqual(self.run_check(licence="own")[0], [])

    def test_credit_needed_when_attribution_required(self):
        problems, _ = self.run_check(licence="CC-BY-4.0", attribution_required=True)
        self.assertTrue(any("credit is empty" in p for p in problems))
        self.assertEqual(self.run_check(licence="CC-BY-4.0", attribution_required=True, credit="A. Person, CC BY 4.0")[0], [])

    def test_out_before_in_and_missing_file(self):
        self.assertTrue(any("must be after" in p for p in self.run_check(**{"in": 5, "out": 4})[0]))
        problems, _ = clips.check(manifest(), Path(tempfile.gettempdir()) / "nowhere-clips")
        self.assertTrue(any("file not found" in p for p in problems))

    def test_length_outside_three_to_ten_seconds_warns_only(self):
        problems, warnings = self.run_check(**{"in": 0, "out": 2})
        self.assertEqual(problems, [])
        self.assertTrue(any("runs 2s" in w for w in warnings))
        self.assertFalse([w for w in self.run_check(**{"in": 0, "out": 3})[1] if "runs" in w])
        self.assertTrue([w for w in self.run_check(**{"in": 0, "out": 11})[1] if "runs" in w])

    def test_sha256_mismatch_is_refused(self):
        problems, _ = self.run_check(sha256="0" * 64)
        self.assertTrue(any("sha256" in p for p in problems))


@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg and ffprobe")
class Trim(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        make_source(self.dir / "clips" / "hall.mp4")  # 10 s, 640x480, 25 fps, with audio

    def test_out_past_the_source_is_refused(self):
        problems, _ = clips.check(manifest(out=11), self.dir)
        self.assertTrue(any("past the end" in p for p in problems))
        self.assertEqual(clips.check(manifest(), self.dir), ([], []))

    def test_trim_is_exact_in_size_fps_and_frames(self):
        out = clips.trim(manifest()["clips"][0], self.dir, 1280, 720, 30)
        self.assertEqual(out.parent, self.dir / "clips" / ".cache")
        v = probe(out, "width", "height", "r_frame_rate", "nb_read_frames", "sample_aspect_ratio", count=True)
        self.assertEqual((v["width"], v["height"], v["r_frame_rate"]), (1280, 720, "30/1"))
        self.assertEqual(int(v["nb_read_frames"]), round(5.5 * 30))  # 165, not a keyframe-rounded length
        self.assertEqual(v["sample_aspect_ratio"], "1:1")

    def test_audio_dropped_unless_kept(self):
        def has_audio(p):
            r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(p)],
                               capture_output=True, text=True)
            return bool(r.stdout.strip())
        c = manifest()["clips"][0]
        self.assertFalse(has_audio(clips.trim(c, self.dir, 640, 360, 25)))
        self.assertTrue(has_audio(clips.trim({**c, "keep_audio": True}, self.dir, 640, 360, 25)))

    def test_cache_is_reused_and_keyed(self):
        c = manifest()["clips"][0]
        a = clips.trim(c, self.dir, 640, 360, 25)
        stamp = a.stat().st_mtime_ns
        self.assertEqual(clips.trim(c, self.dir, 640, 360, 25), a)
        self.assertEqual(a.stat().st_mtime_ns, stamp)  # not re-encoded
        for other in (clips.trim({**c, "out": 7.0}, self.dir, 640, 360, 25), clips.trim(c, self.dir, 640, 360, 30),
                      clips.trim(c, self.dir, 320, 180, 25)):
            self.assertNotEqual(other, a)

    def test_cache_changes_when_the_source_changes(self):
        c = manifest()["clips"][0]
        a = clips.trim(c, self.dir, 640, 360, 25)
        make_source(self.dir / "clips" / "hall.mp4", seconds=9)
        self.assertNotEqual(clips.trim(c, self.dir, 640, 360, 25), a)

    def test_cli_check_and_trim(self):
        (self.dir / "clips.json").write_text(json.dumps(manifest()))
        run = lambda *a: subprocess.run([sys.executable, str(SCRIPTS / "clips.py"), *a], capture_output=True, text=True)
        self.assertEqual(run("check", str(self.dir / "clips.json")).returncode, 0)
        r = run("trim", str(self.dir / "clips.json"), "--size", "640x360", "--fps", "25")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(Path(r.stdout.strip()).is_file())
        bad = copy.deepcopy(manifest(licence="unknown"))
        (self.dir / "clips.json").write_text(json.dumps(bad))
        r = run("check", str(self.dir / "clips.json"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("'unknown'", r.stderr)


class RenderGate(unittest.TestCase):
    def test_render_refuses_before_filming(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "index.html").write_text("<html></html>")
            (d / "clips.json").write_text(json.dumps(manifest(licence="unknown")))
            (d / "clips").mkdir()
            (d / "clips" / "hall.mp4").write_bytes(b"x")
            r = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), "video", str(d / "index.html"), str(d / "o.mp4"), "1"],
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("'unknown'", r.stderr)


if __name__ == "__main__":
    unittest.main()
