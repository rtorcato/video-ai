#!/usr/bin/env bash
# Build the repo-ai example in a scratch folder: film the real CLI and docs site, narrate, retime, render.
#   bash make.sh <scratch-dir>      (needs python3 + playwright, Chrome or CHROME=..., ffmpeg, macOS `say` or another voice)
# Nothing is written into the repo tree. Output: the Resolve package in <scratch>/pkg/ (media/ and the .fcpxml) and <scratch>/short/final.mp4.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
skills="$here/../../skills"
out="${1:?usage: make.sh <scratch-dir>}"
mkdir -p "$out/pkg/source" "$out/short" "$out/demo"
out="$(cd "$out" && pwd)"

# ---- pro: layered Resolve package (16:9) ----
cd "$out/pkg/source"
cp "$here"/pro/* .
cp "$skills"/video-pro/scripts/*.py "$skills"/video-pro/scripts/beats.schema.json .
cp "$skills"/video-voice/scripts/voice.py "$skills"/video-capture/scripts/capture.* .
cp -r "$skills"/video-basic/scripts/fonts .
# the real docs site and the real CLI, as frame sequences (the CLI runs in an empty folder so its output names no local path)
python3 capture.py web https://docs.torcato.dev/repo-ai/ captures/docs --steps steps.json --size 1280x720 --fps 24 --hold 1
python3 capture.py term captures/cli --size 840x472 --cols 52 --rows 15 --fps 24 --cwd "$out/demo" -- \
  "npx @rtorcato/repo-ai --version" "npx @rtorcato/repo-ai loop tier --help"
python3 voice.py narrate beats.json voice/
python3 voice.py retime beats.json voice/
python3 render.py check
python3 render.py all          # writes ../media (camera, graphics, captions, preview); takes several minutes
python3 make_fcpxml.py "$out/pkg"

# ---- short: 9:16 cut, same story in the Prompt style with video-basic ----
cd "$out/short"
cp "$here"/short/* .
cp "$skills"/video-basic/scripts/*.py "$skills"/video-basic/scripts/beats.schema.json .
cp -r "$skills"/video-basic/scripts/fonts .
cp "$skills"/video-voice/scripts/voice.py .
python3 voice.py narrate beats.json voice/
python3 render.py --size 1080x1920 --captions video index.html silent.mp4
python3 render.py subs beats.json
python3 voice.py mix silent.mp4 beats.json final.mp4 --voice-dir voice/
