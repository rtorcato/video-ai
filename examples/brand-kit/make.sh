#!/usr/bin/env bash
# Render the brand-kit example in a scratch folder: narrate, retime, then 16:9 and 9:16 with burned-in captions and subtitle files.
#   bash make.sh <scratch-dir>      (needs python3 + playwright, Chrome or CHROME=..., ffmpeg, macOS `say` or another voice)
# Nothing is written into the repo tree. Output: <scratch>/wide.mp4, <scratch>/tall.mp4, <scratch>/subs.srt and subs.vtt.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
skills="$here/../../skills"
out="${1:?usage: make.sh <scratch-dir>}"
mkdir -p "$out"
cd "$out"
cp -r "$here"/index.html "$here"/beats.json "$here"/brand .
cp "$skills"/video-basic/scripts/*.py "$skills"/video-basic/scripts/beats.schema.json .
cp -r "$skills"/video-basic/scripts/fonts .
cp "$skills"/video-voice/scripts/voice.py .
python3 voice.py narrate beats.json voice/
python3 voice.py retime beats.json voice/
python3 render.py check index.html
python3 render.py --size 1080x1920 check index.html
python3 render.py --captions video index.html wide-silent.mp4
python3 render.py --size 1080x1920 --captions video index.html tall-silent.mp4
python3 render.py subs beats.json
python3 voice.py mix wide-silent.mp4 beats.json wide.mp4 --voice-dir voice/
python3 voice.py mix tall-silent.mp4 beats.json tall.mp4 --voice-dir voice/
