#!/usr/bin/env bash
# Rebuild the live review-page demo in static/demo/review/ from the default video-basic template.
# Needs ffmpeg, playwright and Chrome (see the repo CLAUDE.md). Run from anywhere; writes only static/demo/review/.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
OUT="$ROOT/apps/docs/static/demo/review"
WORK="$(mktemp -d)"
SK="$ROOT/skills/video-basic"
cp -R "$SK/scripts/." "$WORK/"
cp "$SK/templates/index.html" "$SK/templates/beats.json" "$WORK/"
cd "$WORK"
# keep the first two beats (about 8.5 s) so the sample stays small
python3 - <<'PY'
import json
b = json.load(open("beats.json"))
b["beats"] = b["beats"][:2]
b["name"] = "Review page demo"
json.dump(b, open("beats.json", "w"), indent=2)
PY
mkdir -p out
python3 render.py --offline --size 960x540 --fps 24 video index.html out/demo.mp4
python3 render.py --offline --size 540x960 --fps 24 video index.html out/demo-9x16.mp4
python3 render.py review index.html --out review.html --video 16:9=out/demo.mp4 --video 9:16=out/demo-9x16.mp4
mkdir -p "$OUT/out"
cp review.html "$OUT/index.html"
cp out/demo.mp4 out/demo-9x16.mp4 "$OUT/out/"
echo "wrote $OUT (scratch: $WORK, remove when done)"
