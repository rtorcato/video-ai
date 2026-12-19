"""CI check for `render.py check`: the two check.py copies match, a deliberately broken page fails every rule,
and every shipped template passes at 16:9 and, on its vertical layout, at 9:16 (1080x1920, safe-zone rule included). Needs playwright + Chrome. Run from the repo root: python scripts/ci_render_check.py"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASIC = ROOT / "skills" / "video-basic"
PRO = ROOT / "skills" / "video-pro"
RULES = {"text-overflow", "outside-canvas", "card-overlap", "contrast", "determinism"}
errors = []


def run(cmd, cwd):
    return subprocess.run([sys.executable, *cmd], cwd=cwd, capture_output=True, text=True)


if (BASIC / "scripts" / "check.py").read_bytes() != (PRO / "scripts" / "check.py").read_bytes():
    errors.append("skills/video-basic/scripts/check.py and skills/video-pro/scripts/check.py differ; keep them identical")

broken = run([str(BASIC / "scripts" / "render.py"), "check", str(ROOT / "scripts" / "fixtures" / "broken.html")], ROOT)
if broken.returncode == 0:
    errors.append("check passed on scripts/fixtures/broken.html; it must fail")
else:
    hit = {i["check"] for f in json.loads(broken.stdout)["frames"] for i in f["issues"]}
    if hit != RULES:
        errors.append(f"broken fixture should trip {sorted(RULES)}, tripped {sorted(hit)}")

pages = [BASIC / "templates" / "index.html", *sorted(BASIC.glob("templates/*/index.html"))]
sys.path.insert(0, str(BASIC / "scripts"))
from parallel import VERTICAL_STAGE, stage_for  # noqa: E402

LANDSCAPE_ONLY = {"overlay-styles", "overlay-clips"}  # 16:9 only for now: no vertical layout of the overlay styles yet

for page in pages:
    res = run([str(BASIC / "scripts" / "render.py"), "check", str(page)], ROOT)
    if res.returncode != 0:
        errors.append(f"{page.relative_to(ROOT)} failed check:\n{res.stderr}")
    if page.parent.name in LANDSCAPE_ONLY:
        continue
    if stage_for(page, 1080, 1920) != VERTICAL_STAGE:
        errors.append(f"{page.relative_to(ROOT)} has no vertical layout (<meta name=\"video-ai:stages\" ...>)")
        continue
    res = run([str(BASIC / "scripts" / "render.py"), "--size", "1080x1920", "check", str(page)], ROOT)
    if res.returncode != 0:
        errors.append(f"{page.relative_to(ROOT)} failed check at 1080x1920:\n{res.stderr}")

with tempfile.TemporaryDirectory() as tmp:  # video-pro reads beats.json next to its render.py, like a user's copy
    for f in (*(PRO / "templates").glob("*"), *(PRO / "scripts" / n for n in ("render.py", "check.py", "beats.py", "beats.schema.json"))):
        shutil.copy(f, tmp)
    res = run(["render.py", "check"], tmp)
    if res.returncode != 0:
        errors.append(f"video-pro template failed check:\n{res.stderr}")
    res = run(["render.py", "--size", "1080x1920", "check"], tmp)
    if res.returncode != 0:
        errors.append(f"video-pro template failed check at 1080x1920:\n{res.stderr}")

for e in errors:
    print("FAIL", e)
if errors:
    sys.exit(1)
print(f"ok: {len(pages)} video-basic pages (16:9, and 9:16 where they have it) and the video-pro template pass; the broken fixture fails all {len(RULES)} rules")
