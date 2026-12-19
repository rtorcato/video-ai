#!/usr/bin/env python3
"""Voice level per video frame, for the overlay styles' waveform.

  python3 overlay_rms.py <audio-or-video> [--fps 30] [--into beats.json]

Decodes the audio with ffmpeg (mono, 16 kHz), takes the RMS of each frame's slice and prints a JSON array. With
--into, it writes the array to overlayStyle.rms (and overlayStyle.rmsFps) in that beats.json instead. Needs ffmpeg."""
import array
import json
import math
import subprocess
import sys
from pathlib import Path

RATE = 16000


def levels(path, fps):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    pcm = array.array("h")
    pcm.frombytes(raw[: len(raw) // 2 * 2])
    step = RATE / fps
    out = []
    for i in range(int(len(pcm) / step)):
        part = pcm[int(i * step):int((i + 1) * step)]
        out.append(round(math.sqrt(sum(s * s for s in part) / max(1, len(part))) / 32768, 4))
    return out


def main(argv):
    args, fps, into = [], 30, None
    it = iter(argv)
    for a in it:
        if a == "--fps":
            fps = int(next(it, 0) or 0)
        elif a == "--into":
            into = Path(next(it, ""))
        else:
            args.append(a)
    if len(args) != 1 or fps < 1:
        raise SystemExit(__doc__)
    rms = levels(args[0], fps)
    if into:
        data = json.loads(into.read_text())
        data.setdefault("overlayStyle", {}).update({"rms": rms, "rmsFps": fps})
        into.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        print(f"wrote {len(rms)} levels to {into}")
    else:
        print(json.dumps(rms))


if __name__ == "__main__":
    main(sys.argv[1:])
