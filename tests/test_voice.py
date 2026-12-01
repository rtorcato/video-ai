"""video-voice: retiming maths, take alignment, and (where a local voice and ffmpeg exist) the whole
narrate -> retime -> mix path ending at the target loudness.

Run from the repo root: python -m unittest discover -s tests
"""
import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VOICE_DIR = ROOT / "skills" / "video-voice" / "scripts"
sys.path.insert(0, str(VOICE_DIR))
import beats  # noqa: E402
import voice  # noqa: E402

DATA = {
    "beats": [
        {"id": "a", "start": 0, "end": 4, "vo": "one two three four"},
        {"id": "b", "start": 4, "end": 6, "vo": "five six"},
        {"id": "c", "start": 6, "end": 10, "name": "silent beat"},
    ],
    "captions": [{"id": "k1", "start": 4.5, "end": 5.5, "text": "hi"}],
}


class RetimeMathTest(unittest.TestCase):
    def test_lengths_follow_narration_and_keep_silent_beats(self):
        man = {"beats": {"a": {"seconds": 6.0}, "b": {"seconds": 0.5}}}
        lengths = voice.retime_from_voice(DATA, man, lead=0.25, tail=0.5, min_beat=2.0)
        self.assertEqual(lengths, [6.75, 2.0, 4])  # long line grows, short line floors at min, silent keeps its 4s

    def test_applied_beats_validate_and_captions_move_with_their_beat(self):
        data = copy.deepcopy(DATA)
        voice.apply_bounds(data, [6.75, 2.0, 4])
        self.assertEqual([b["start"] for b in data["beats"]], [0, 6.75, 8.75])
        self.assertEqual(beats.problems(data), [])
        c = data["captions"][0]  # sat 0.5-1.5s into a 2s beat that is still 2s long
        self.assertAlmostEqual(c["start"], 6.75 + 0.5)
        self.assertAlmostEqual(c["end"], 6.75 + 1.5)


class TakeTest(unittest.TestCase):
    TRANSCRIPT = {"transcription": [
        {"offsets": {"from": 0, "to": 4000}, "text": " one two three four"},
        {"offsets": {"from": 5000, "to": 7000}, "text": " five six"},
    ]}

    def test_boundary_sits_in_the_pause_between_lines(self):
        data = copy.deepcopy(DATA)
        data["beats"].pop()
        lengths = voice.retime_from_take(data, self.TRANSCRIPT, take_seconds=7.2, tail=0.5)
        self.assertAlmostEqual(lengths[0], 4.5)  # boundary halfway through the 4.0-5.0 pause
        self.assertAlmostEqual(sum(lengths), 7.5)  # last word ends at 7.0, plus the tail

    def test_a_beat_without_vo_is_refused(self):
        with self.assertRaises(SystemExit):
            voice.retime_from_take(copy.deepcopy(DATA), self.TRANSCRIPT, 7.2, 0.5)


class PiperTest(unittest.TestCase):
    def test_piper_gets_the_text_on_stdin_without_a_stdin_clash(self):
        """run() must not set stdin when input= is given, or subprocess.run raises ValueError."""
        from unittest import mock
        seen = []

        def fake_run(cmd, **kw):
            seen.append((cmd, kw))
            if cmd[0] == "piper":
                Path(cmd[cmd.index("--output_file") + 1]).write_bytes(b"x")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with tempfile.TemporaryDirectory() as td, mock.patch.object(voice.subprocess, "run", fake_run):
            voice.synth("piper", "hello there", Path(td) / "o.wav", "model.onnx", None, None)
        piper = next(kw for cmd, kw in seen if cmd[0] == "piper")
        self.assertEqual(piper["input"], "hello there")
        self.assertNotIn("stdin", piper)
        ffmpeg = next(kw for cmd, kw in seen if cmd[0] == "ffmpeg")
        self.assertEqual(ffmpeg["stdin"], subprocess.DEVNULL)


def have_voice():
    try:
        voice.pick_engine("auto")
    except SystemExit:
        return False
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


@unittest.skipUnless(have_voice(), "needs ffmpeg and a local voice (say, espeak-ng or piper)")
class EndToEndTest(unittest.TestCase):
    def test_narrate_retime_mix_hits_the_target_loudness(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src = ROOT / "skills" / "video-basic" / "templates" / "beats.json"
            shutil.copyfile(src, td / "beats.json")
            vdir, out = td / "voice", td / "out.mp4"
            self.assertEqual(voice.main(["narrate", str(td / "beats.json"), str(vdir)]), 0)
            self.assertEqual(voice.main(["retime", str(td / "beats.json"), str(vdir)]), 0)
            data = beats.load(td / "beats.json")
            total = beats.duration(data)
            self.assertTrue((td / "beats.orig.json").exists())
            subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=160x90:r=10",
                            "-t", f"{total}", "-pix_fmt", "yuv420p", str(td / "v.mp4")], check=True)
            subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:r=48000",
                            "-t", "3", str(td / "bed.wav")], check=True)
            self.assertEqual(voice.main(["mix", str(td / "v.mp4"), str(td / "beats.json"), str(out),
                                         "--voice-dir", str(vdir), "--music", str(td / "bed.wav")]), 0)
            kinds = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(out)],
                                   capture_output=True, text=True, check=True).stdout.split()
            self.assertEqual(sorted(kinds), ["audio", "video"])
            log = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-i", str(out), "-af", "ebur128", "-f", "null", "-"],
                                 capture_output=True, text=True).stderr
            lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
            self.assertAlmostEqual(lufs, -14.0, delta=1.5)

    def test_mix_refuses_narration_that_overruns_its_beat(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            shutil.copyfile(ROOT / "skills" / "video-basic" / "templates" / "beats.json", td / "beats.json")
            data = json.loads((td / "beats.json").read_text())
            voice.main(["narrate", str(td / "beats.json"), str(td / "voice")])
            data["beats"][0]["end"] = 0.3  # the first line can't fit in 0.3s
            data["beats"][1]["start"] = 0.3
            (td / "short.json").write_text(json.dumps(data))
            with self.assertRaises(SystemExit):
                voice.main(["mix", str(td / "none.mp4"), str(td / "short.json"), str(td / "o.mp4"), "--voice-dir", str(td / "voice")])


if __name__ == "__main__":
    unittest.main()
