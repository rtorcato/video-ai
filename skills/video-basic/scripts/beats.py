"""Load and check a beats.json, the one script format every video-ai template reads.

  python3 beats.py <beats.json> [...]     -> "ok" per file, or every problem with its JSON path

The shape lives in beats.schema.json next to this file (JSON Schema). This module checks the subset
of JSON Schema that file uses, with no third-party packages, then the timing rules a schema can't
express: beats start at 0, run in order with no gaps or overlaps, and every id is unique.

Pages can't fetch() a file over file://, so renderers call write_js() to put the checked beats in a
beats.js next to the page, which the page loads with <script src="beats.js">.

Keep the copies in skills/video-basic/scripts/ and skills/video-pro/scripts/ identical (CI checks).
"""
import json
import re
import sys
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parent / "beats.schema.json"
EPS = 1e-6
TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
}


class BeatsError(ValueError):
    """beats.json failed the check; .problems lists every reason."""

    def __init__(self, path, problems):
        self.problems = problems
        super().__init__(f"{path}: {len(problems)} problem(s)\n" + "\n".join("  " + p for p in problems))


def _resolve(node, root):
    while "$ref" in node:
        ref = node["$ref"]
        if not ref.startswith("#/"):
            raise ValueError(f"unsupported $ref {ref}")
        node = root
        for part in ref[2:].split("/"):
            node = node[part]
    return node


def _check(value, node, root, where, out):
    node = _resolve(node, root)
    if "enum" in node and value not in node["enum"]:
        out.append(f"{where}: {value!r} is not one of {', '.join(map(repr, node['enum']))}")
        return
    t = node.get("type")
    if t and not TYPES[t](value):
        out.append(f"{where}: expected {t}, got {type(value).__name__} {json.dumps(value)[:40]}")
        return
    if isinstance(value, str):
        if len(value) < node.get("minLength", 0):
            out.append(f"{where}: must not be empty")
        if "pattern" in node and not re.search(node["pattern"], value):
            out.append(f"{where}: {value!r} must match {node['pattern']}")
    if TYPES["number"](value):
        if "minimum" in node and value < node["minimum"]:
            out.append(f"{where}: {value} is below {node['minimum']}")
        if "exclusiveMinimum" in node and value <= node["exclusiveMinimum"]:
            out.append(f"{where}: {value} must be greater than {node['exclusiveMinimum']}")
    if isinstance(value, list):
        if len(value) < node.get("minItems", 0):
            out.append(f"{where}: needs at least {node['minItems']} item(s)")
        if "items" in node:
            for i, v in enumerate(value):
                _check(v, node["items"], root, f"{where}[{i}]", out)
    if isinstance(value, dict):
        for k in node.get("required", []):
            if k not in value:
                out.append(f"{where}: missing required '{k}'")
        props = node.get("properties", {})
        for k, v in value.items():
            if k in props:
                _check(v, props[k], root, f"{where}.{k}", out)


def _timing(data, out):
    beats = data.get("beats")
    if not isinstance(beats, list):
        return
    seen, prev = {}, None
    for i, b in enumerate(beats):
        if not isinstance(b, dict):
            continue
        bid, s, e = b.get("id"), b.get("start"), b.get("end")
        label = f"beats[{i}]" + (f" ({bid})" if isinstance(bid, str) else "")
        if isinstance(bid, str):
            if bid in seen:
                out.append(f"{label}: id '{bid}' is already used by beats[{seen[bid]}]")
            seen[bid] = i
        if not (TYPES["number"](s) and TYPES["number"](e)):
            prev = None
            continue
        if e <= s:
            out.append(f"{label}: end {e} must be after start {s}")
        if i == 0 and abs(s) > EPS:
            out.append(f"{label}: the first beat must start at 0, not {s}")
        if prev is not None:
            if s < prev[1] - EPS:
                out.append(f"{label}: starts at {s}, before {prev[0]} ends at {prev[1]} (overlap or out of order)")
            elif s > prev[1] + EPS:
                out.append(f"{label}: starts at {s}, but {prev[0]} ends at {prev[1]} (gap)")
        prev = (bid if isinstance(bid, str) else f"beats[{i}]", e)
    for i, c in enumerate(data.get("captions") or []):
        if isinstance(c, dict) and TYPES["number"](c.get("start")) and TYPES["number"](c.get("end")):
            if c["end"] <= c["start"]:
                out.append(f"captions[{i}]: end {c['end']} must be after start {c['start']}")


OVERLAY_NEEDS = {  # per overlay type: the fields it can't be drawn without
    "lower-third": ("name", "start", "end"),
    "callout": ("label", "target", "start", "end"),
    "title": ("title", "start", "end"),
    "progress": (),
}


def _overlays(data, out):
    for i, o in enumerate(data.get("overlays") or []):
        if not isinstance(o, dict) or o.get("type") not in OVERLAY_NEEDS:
            continue
        out += [f"overlays[{i}] ({o['type']}): missing required '{k}'" for k in OVERLAY_NEEDS[o["type"]] if k not in o]
        if TYPES["number"](o.get("start")) and TYPES["number"](o.get("end")) and o["end"] <= o["start"]:
            out.append(f"overlays[{i}] ({o['type']}): end {o['end']} must be after start {o['start']}")


def problems(data):
    """Every problem with already-parsed beats data, as 'json.path: message' strings ([] = valid)."""
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    out = []
    _check(data, schema, schema, "$", out)
    _timing(data, out)
    _overlays(data, out)
    return out


def load(path, require=()):
    """Read, parse and check a beats.json. `require` adds top-level keys this caller needs."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise BeatsError(path, ["file not found"]) from None
    except json.JSONDecodeError as e:
        raise BeatsError(path, [f"not valid JSON: {e}"]) from None
    out = problems(data)
    if isinstance(data, dict):
        out += [f"$: missing required '{k}' (needed here)" for k in require if k not in data]
    if out:
        raise BeatsError(path, out)
    return data


PRO_KEYS = ("project", "fps", "width", "height", "window", "captions")  # top-level keys video-pro needs


def load_pro(path):
    """load() plus what video-pro's renderer and FCPXML export need: PRO_KEYS, and a mode and name per beat."""
    data = load(path, require=PRO_KEYS)
    bad = [f"beats[{i}] ({b['id']}): video-pro needs 'mode' and 'name'" for i, b in enumerate(data["beats"])
           if "mode" not in b or "name" not in b]
    if bad:
        raise BeatsError(path, bad)
    return data


def duration(data):
    return float(data["beats"][-1]["end"])


def write_js(data, page_dir):
    """Write page_dir/beats.js so a file:// page can read the beats as window.BEATS."""
    js = "window.BEATS=" + json.dumps(data, ensure_ascii=False) + ";\nwindow.CFG=window.BEATS;\n"
    out = Path(page_dir) / "beats.js"
    out.write_text(js, encoding="utf-8")
    return out


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    bad = 0
    for p in argv:
        try:
            data = load(p)
            print(f"ok {p} ({len(data['beats'])} beats, {duration(data):g}s)")
        except BeatsError as e:
            bad += 1
            print(e, file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
