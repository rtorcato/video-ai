"""CI check: every skills/*/SKILL.md has valid YAML frontmatter (name + description) and every
file path it references exists. Needs PyYAML. Run from the repo root: python scripts/ci_skill_lint.py"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PATH_TOKEN = re.compile(r"^[\w.][\w./-]*\.\w+$")  # looks like a file path with an extension
# Runtime paths the skill tells the user to create/run, not files in this repo.
IGNORE_PREFIXES = ("source/", "fusion/", "stills/")
errors = []


def check(skill: Path) -> None:
    rel = skill.relative_to(ROOT)
    text = skill.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        errors.append(f"{rel}: missing YAML frontmatter")
        return
    try:
        meta = yaml.safe_load(m.group(1))
    except yaml.YAMLError as e:
        errors.append(f"{rel}: invalid YAML frontmatter: {e}")
        return
    if not isinstance(meta, dict):
        errors.append(f"{rel}: frontmatter is not a mapping")
        return
    for key in ("name", "description"):
        if not isinstance(meta.get(key), str) or not meta[key].strip():
            errors.append(f"{rel}: frontmatter needs a non-empty '{key}'")
    if meta.get("name") != skill.parent.name:
        errors.append(f"{rel}: name {meta.get('name')!r} does not match folder {skill.parent.name!r}")

    body = text[m.end():]
    refs = set(re.findall(r"\]\(([^)\s]+)\)", body))
    refs |= {t for t in re.findall(r"`([^`\n]+)`", body) if "/" in t and PATH_TOKEN.match(t)}
    for ref in sorted(refs):
        if re.match(r"^[a-z]+:", ref) or ref.startswith("#"):
            continue  # URLs and in-page anchors
        target = ref.split("#")[0]
        if not target or target.startswith(IGNORE_PREFIXES):
            continue
        # resolve against this skill, or (a "the other skill's file" mention) any skill folder
        if not any((d / target).exists() for d in [skill.parent, *(ROOT / "skills").iterdir()]):
            errors.append(f"{rel}: references missing file {ref}")


skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
if not skills:
    errors.append("no skills/*/SKILL.md found")
for s in skills:
    check(s)
for e in errors:
    print("ERROR", e)
print(f"checked {len(skills)} skills, {len(errors)} errors")
sys.exit(1 if errors else 0)
