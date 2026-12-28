"""`video-ai`: one place to see and run the skill scripts.

Every subcommand forwards its arguments, untouched, to a script under skills/<skill>/scripts/.
Nothing here replaces a script, and no SKILL.md depends on this file.
"""
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple


class Command(NamedTuple):
    name: tuple  # words typed after `video-ai`
    skill: str
    script: str  # file name under skills/<skill>/scripts/
    summary: str


COMMANDS = [
    Command(("render",), "video-basic", "render.py", "film a page: stills, video, sheet, check, validate, kit, subs, review, compose, grade"),
    Command(("validate",), "video-basic", "beats.py", "check beats.json files, change nothing"),
    Command(("clips",), "video-basic", "clips.py", "check clips.json and cut its clips (check | trim)"),
    Command(("subs",), "video-basic", "subs.py", "SRT and WebVTT from the beats' vo lines"),
    Command(("review",), "video-basic", "review.py", "write the local review page"),
    Command(("compose",), "video-basic", "compose.py", "put a recorded take into the page's camera box"),
    Command(("overlay-rms",), "video-basic", "overlay_rms.py", "voice level per frame, for the overlay styles' waveform"),
    Command(("grade",), "video-basic", "grade.py", "colour-grade a finished video (apply | check)"),
    Command(("pro", "render"), "video-pro", "render.py", "render the layers for the Resolve timeline"),
    Command(("pro", "fcpxml"), "video-pro", "make_fcpxml.py", "write the FCPXML timeline"),
    Command(("voice",), "video-voice", "voice.py", "narrate | retime | mix"),
    Command(("capture",), "video-capture", "capture.py", "film a web UI or real terminal output (web | term)"),
    Command(("generate",), "video-generate", "generate.py", "optional, Higgsfield credits: price | run | fetch | log"),
]

# Scripts that are imported by the ones above, never run on their own. The completeness test
# requires every other script under skills/*/scripts/ to be reachable through COMMANDS.
LIBRARY_SCRIPTS = {"beats.py", "check.py", "parallel.py", "publish.py"}

SKILL_ORDER = ["video-basic", "video-pro", "video-voice", "video-capture", "video-generate"]


def skills_dir() -> Path:
    """The bundled copy inside an installed wheel, else the repo's skills/ folder."""
    here = Path(__file__).resolve().parent
    for c in (here / "skills", here.parent / "skills"):
        if c.is_dir():
            return c
    raise SystemExit("video-ai: cannot find the skills folder")


def script_path(cmd: Command) -> Path:
    return skills_dir() / cmd.skill / "scripts" / cmd.script


def help_text() -> str:
    lines = ["usage: video-ai <command> [args...]", "",
             "Forwards to the skill scripts with their own arguments; run a command with --help for its usage.", ""]
    for skill in SKILL_ORDER:
        lines.append(f"{skill}:")
        for c in (c for c in COMMANDS if c.skill == skill):
            lines.append(f"  {' '.join(c.name):<14} {c.summary}")
        lines.append("")
    lines += ["setup:", f"  {'doctor':<14} check Python, ffmpeg, Playwright and Chrome; print a fix for each missing one", ""]
    return "\n".join(lines)


def find(argv):
    for c in sorted(COMMANDS, key=lambda c: -len(c.name)):
        if tuple(argv[:len(c.name)]) == c.name:
            return c, argv[len(c.name):]
    return None, argv


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(help_text())
        return 0
    if argv[0] == "doctor":
        from .doctor import run
        return run()
    cmd, rest = find(argv)
    if cmd is None:
        print(f"video-ai: unknown command {' '.join(argv[:2])!r}\n", file=sys.stderr)
        print(help_text(), file=sys.stderr)
        return 2
    try:
        return subprocess.call([sys.executable, str(script_path(cmd)), *rest])
    except KeyboardInterrupt:
        return 130
