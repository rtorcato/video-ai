"""publish kit: chapters from beat starts, title options and the PUBLISH.md text. (The thumbnail and loop
need Chrome and ffmpeg; CI's render smoke test runs `render.py kit` for those.)

Run from the repo root: python -m unittest discover -s tests
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "video-basic" / "scripts"))
import beats  # noqa: E402
import publish  # noqa: E402


def make(lengths, **top):
    t, out = 0.0, []
    for i, n in enumerate(lengths):
        out.append({"id": f"b{i + 1}", "start": t, "end": t + n, "title": f"*Beat* {i + 1}"})
        t += n
    return {"beats": out, **top}


class ChapterTest(unittest.TestCase):
    def test_every_long_beat_is_a_chapter_from_zero(self):
        self.assertEqual(publish.chapters(make([12, 15, 30])), [(0, "Beat 1"), (12, "Beat 2"), (27, "Beat 3")])

    def test_short_beats_fold_forward_and_chapters_start_on_beats(self):
        data = make([4, 4, 4, 12, 3, 11, 2])
        chs = publish.chapters(data)
        starts = {b["start"] for b in data["beats"]}
        self.assertEqual(chs[0][0], 0)
        self.assertTrue(all(s in starts for s, _ in chs))
        ends = [s for s, _ in chs[1:]] + [beats.duration(data)]
        self.assertTrue(all(e - s >= 10 for (s, _), e in zip(chs, ends)), chs)

    def test_short_last_chapter_joins_the_one_before(self):
        self.assertEqual(publish.chapters(make([12, 3])), [(0, "Beat 1")])

    def test_min_zero_keeps_every_beat(self):
        self.assertEqual(len(publish.chapters(make([1, 1, 1]), 0)), 3)

    def test_stamps(self):
        self.assertEqual([publish.stamp(s) for s in (0, 59.9, 61, 3725)], ["00:00", "00:59", "01:01", "1:02:05"])


class DisclosureTest(unittest.TestCase):
    """PUBLISH.md reminds about YouTube's AI rule when clips.json lists a generated clip that may look real."""

    CLIP = {"id": "harbour", "file": "clips/harbour.mp4", "in": 0, "out": 5, "source": "generated",
            "tool": "Google Flow", "licence": "own"}

    def publish(self, *clips_, raw=None):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "beats.json").write_text(json.dumps(make([12, 12, 12])))
            if clips_ or raw is not None:
                (d / "clips.json").write_text(raw if raw is not None else json.dumps({"version": 1, "clips": list(clips_)}))
            r = subprocess.run([sys.executable, str(ROOT / "skills" / "video-basic" / "scripts" / "render.py"), "publish",
                                str(d / "beats.json")], capture_output=True, text=True)
            md = d / "PUBLISH.md"
            return r, md.read_text() if md.is_file() else ""

    def test_a_generated_clip_gets_the_note(self):
        for extra in ({}, {"realistic": True}):
            r, md = self.publish({**self.CLIP, **extra})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("## Before you upload", md)
            self.assertIn("`harbour` (Google Flow)", md)
            self.assertIn(publish.YT_AI_RULE, md)
            self.assertIn("before you upload", r.stdout)

    def test_no_note_without_a_realistic_generated_clip(self):
        own = {**self.CLIP, "source": "local"}
        for clips_ in ((), (own,), ({**self.CLIP, "realistic": False},)):
            r, md = self.publish(*clips_)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("Before you upload", md, clips_)
            self.assertNotIn("before you upload", r.stdout)

    def test_a_broken_clips_json_stops_rather_than_drop_the_note(self):
        r, md = self.publish(raw="{")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not valid JSON", r.stderr)
        self.assertEqual(md, "")


class TextTest(unittest.TestCase):
    def test_plain_drops_markup(self):
        self.assertEqual(publish.plain("Tech [+led], <b>retail</b> *lagged*."), "Tech led, retail lagged.")

    def test_titles_and_md(self):
        data = make([12, 12, 12], name="widget", tagline="Ship faster.", url="example.com")
        titles = publish.title_options(data)
        self.assertEqual(titles[0], "widget: Ship faster.")
        self.assertEqual(len(titles), len({t.lower() for t in titles}))
        md = publish.publish_md(data)
        self.assertIn("00:00 Beat 1\n00:12 Beat 2\n00:24 Beat 3", md)
        self.assertIn("example.com", md)
        self.assertNotIn("only with 3 or more", md)

    def test_backticks_in_beat_text_keep_the_fence_closed(self):
        data = make([12, 12, 12], name="x", tagline="run ```rm``` first")
        md = publish.publish_md(data)
        self.assertIn("````text\n", md)
        self.assertIn("\n````\n", md)

    def test_bad_time_is_a_clean_error(self):
        with self.assertRaises(SystemExit) as e:
            publish._num("soon", "t")
        self.assertIn("number of seconds", str(e.exception))

    def test_every_template_makes_a_publish_md(self):
        for f in (ROOT / "skills" / "video-basic" / "templates").rglob("beats.json"):
            md = publish.publish_md(beats.load(f))
            self.assertIn("\n00:00 ", md, f)


if __name__ == "__main__":
    unittest.main()
