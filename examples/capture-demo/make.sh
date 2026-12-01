#!/usr/bin/env bash
# Capture a local page and a terminal session, then film a card that shows both.
# Run from anywhere; works in a scratch copy so the repo tree stays clean.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SK="$HERE/../../skills"
WORK="${1:-$(mktemp -d)}"
mkdir -p "$WORK"
cp "$HERE"/{app.html,steps.json,card.html} "$WORK/"
cp "$SK"/video-capture/scripts/{capture.py,capture.js} "$SK"/video-basic/scripts/*.py "$SK"/video-basic/scripts/beats.schema.json "$WORK/"
cp -R "$SK"/video-basic/scripts/fonts "$WORK/"
cd "$WORK"
python3 capture.py web "file://$WORK/app.html" out/web --steps steps.json --size 880x560 --fps 15
python3 capture.py term out/term --size 840x560 --fps 15 --cols 60 --rows 14 -- \
  "echo 'real output, not a mock-up'" "python3 --version" "ls -1 | head -4"
python3 render.py video card.html card.mp4
echo "wrote $WORK/card.mp4"
