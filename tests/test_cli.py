"""The CLI only forwards; these keep the mapping complete and the forwarding honest."""
import contextlib
import io
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from video_ai import cli, doctor  # noqa: E402


class Mapping(unittest.TestCase):
    def test_every_script_is_reachable(self):
        targets = {(c.skill, c.script) for c in cli.COMMANDS}
        for path in sorted((ROOT / "skills").glob("*/scripts/*.py")):
            if path.name in cli.LIBRARY_SCRIPTS:
                continue
            self.assertIn((path.parent.parent.name, path.name), targets, f"{path} has no video-ai subcommand")

    def test_every_target_exists(self):
        for c in cli.COMMANDS:
            self.assertTrue(cli.script_path(c).is_file(), c)

    def test_library_scripts_are_not_entry_points(self):
        for c in cli.COMMANDS:
            self.assertNotIn(c.script, cli.LIBRARY_SCRIPTS - {"beats.py"}, c)

    def test_help_lists_every_command(self):
        text = cli.help_text()
        for c in cli.COMMANDS:
            self.assertIn(" ".join(c.name), text)
        self.assertIn("doctor", text)

    def test_longest_prefix_wins(self):
        c, rest = cli.find(["pro", "render", "x"])
        self.assertEqual((c.script, rest), ("render.py", ["x"]))
        self.assertEqual(c.skill, "video-pro")
        self.assertIsNone(cli.find(["pro"])[0])


class Forwarding(unittest.TestCase):
    def test_validate_forwards_arguments_and_exit_code(self):
        fixture = next((ROOT / "tests" / "fixtures").rglob("beats.json"), None)
        if fixture is None:
            self.skipTest("no beats.json fixture")
        direct = subprocess.run([sys.executable, str(ROOT / "skills/video-basic/scripts/beats.py"), str(fixture)],
                                capture_output=True, text=True)
        out = subprocess.run([sys.executable, "-m", "video_ai", "validate", str(fixture)],
                             capture_output=True, text=True, cwd=ROOT)
        self.assertEqual((out.returncode, out.stdout), (direct.returncode, direct.stdout))

    def test_unknown_command_exits_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["nope"]), 2)

    def test_help_exits_0(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["--help"]), 0)


class Doctor(unittest.TestCase):
    def test_exit_code_follows_checks(self):
        orig = doctor.CHECKS
        try:
            doctor.CHECKS = [("a", lambda: (True, "x", ""))]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(doctor.run(), 0)
            doctor.CHECKS = [("a", lambda: (False, "x", "do this"))]
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(doctor.run(), 1)
            self.assertIn("fix: do this", buf.getvalue())
        finally:
            doctor.CHECKS = orig


if __name__ == "__main__":
    unittest.main()
