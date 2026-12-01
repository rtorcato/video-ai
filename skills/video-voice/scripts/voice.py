"""Give a video-ai video a voice: narrate each beat's `vo` line, retime beats.json to the spoken
length, and mux the narration (plus an optional music bed) onto the render.

  python3 voice.py narrate <beats.json> <voice-dir> [--engine auto|say|espeak|piper|cmd] [--voice V] [--rate N]
                                                    [--engine-cmd "tool {text_file} {out}"]
      -> <voice-dir>/<beat id>.wav per beat with a vo line, plus voice.json (what was said, how long)
  python3 voice.py retime <beats.json> <voice-dir> [--lead 0.25] [--tail 0.5] [--min-beat 2] [--out F]
      -> rewrites beat start/end so every beat is as long as its narration (original kept as beats.orig.json)
  python3 voice.py retime <beats.json> --take take.wav [--transcript take.json | --model ggml-base.en.bin]
      -> same, but times the beats from your own recording (whisper.cpp transcript, run for you if needed)
  python3 voice.py mix <video.mp4> <beats.json> <out.mp4> --voice-dir <voice-dir> [--music bed.wav] [--lufs -14]
      -> narration (and ducked music) normalised to the target loudness, muxed onto the video
  python3 voice.py mix <video.mp4> <beats.json> <out.mp4> --take take.wav [...]   (your take as the voice track)

Everything runs offline with local voices: macOS `say`, espeak-ng, or Piper (set PIPER_MODEL to a
.onnx voice). Any other local or hosted voice (Kokoro, a cloud API) plugs in with --engine-cmd, a
command template with {text_file} (UTF-8 text to speak) and {out} (a wav/aiff/mp3 to write); nothing
is ever sent to a hosted service unless you pass one. Needs ffmpeg and ffprobe.
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beats  # noqa: E402

LEAD, TAIL, MIN_BEAT = 0.25, 0.5, 2.0  # seconds: silence before a line, after it, shortest beat


def die(msg):
    raise SystemExit(f"voice.py: {msg}")


def run(cmd, **kw):
    try:
        if "input" not in kw:  # stdin and input are mutually exclusive in subprocess.run
            kw.setdefault("stdin", subprocess.DEVNULL)
        return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)
    except FileNotFoundError:
        die(f"{cmd[0]} not found; install it first")
    except subprocess.CalledProcessError as e:
        die(f"{cmd[0]} failed:\n{(e.stderr or e.stdout or '').strip()[-1500:]}")


def probe_seconds(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]).stdout
    return float(out.strip().rstrip(","))


# ---- engines -----------------------------------------------------------------------------------

def pick_engine(name):
    if name != "auto":
        return name
    if shutil.which("say"):
        return "say"
    if shutil.which("piper") and os.environ.get("PIPER_MODEL"):
        return "piper"
    for exe in ("espeak-ng", "espeak"):
        if shutil.which(exe):
            return "espeak"
    die("no local voice found. Use macOS `say`, install espeak-ng, or Piper (set PIPER_MODEL), "
        "or pass --engine-cmd")


def synth(engine, text, out_wav, voice, rate, engine_cmd):
    """Speak `text` into out_wav (48 kHz mono 16-bit wav)."""
    with tempfile.TemporaryDirectory() as td:
        txt, raw = Path(td, "line.txt"), Path(td, "raw")
        txt.write_text(text, encoding="utf-8")
        if engine == "say":
            raw = raw.with_suffix(".aiff")
            cmd = ["say", "-o", str(raw), "-f", str(txt)] + (["-v", voice] if voice else []) + (["-r", str(rate)] if rate else [])
            run(cmd)
        elif engine == "espeak":
            raw = raw.with_suffix(".wav")
            exe = shutil.which("espeak-ng") or shutil.which("espeak") or "espeak-ng"
            run([exe, "-w", str(raw), "-f", str(txt)] + (["-v", voice] if voice else []) + (["-s", str(rate)] if rate else []))
        elif engine == "piper":
            model = voice or os.environ.get("PIPER_MODEL")
            if not model:
                die("piper needs a voice model: --voice path/to/model.onnx or PIPER_MODEL")
            raw = raw.with_suffix(".wav")
            run(["piper", "--model", model, "--output_file", str(raw)], input=text)
        elif engine == "cmd":
            if not engine_cmd:
                die('--engine cmd needs --engine-cmd "tool {text_file} {out}"')
            raw = raw.with_suffix(".wav")
            run([a.format(text_file=txt, out=raw) for a in shlex.split(engine_cmd)])
            if not raw.exists():
                die("--engine-cmd did not write {out}")
        else:
            die(f"unknown engine {engine!r}")
        run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)])


def cache_key(engine, voice, rate, engine_cmd, text):
    return hashlib.sha256(json.dumps([engine, voice, rate, engine_cmd, text]).encode()).hexdigest()[:16]


def narrate(args):
    data = beats.load(args.beats)
    engine = pick_engine(args.engine)
    outdir = Path(args.voice_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    mpath = outdir / "voice.json"
    old = json.loads(mpath.read_text()) if mpath.exists() else {"beats": {}}
    manifest = {"engine": engine, "voice": args.voice, "lead": args.lead, "tail": args.tail, "beats": {}}
    spoken = 0
    for b in data["beats"]:
        text = (b.get("vo") or "").strip()
        if not text:
            continue
        key = cache_key(engine, args.voice, args.rate, args.engine_cmd, text)
        wav = outdir / f"{b['id']}.wav"
        prev = old["beats"].get(b["id"], {})
        if prev.get("key") != key or not wav.exists():
            synth(engine, text, wav, args.voice, args.rate, args.engine_cmd)
            spoken += 1
        manifest["beats"][b["id"]] = {"text": text, "file": wav.name, "key": key, "seconds": round(probe_seconds(wav), 3)}
    if not manifest["beats"]:
        die("no beat has a vo line, so there is nothing to narrate")
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    total = sum(v["seconds"] for v in manifest["beats"].values())
    print(f"ok {len(manifest['beats'])} lines ({spoken} spoken, {total:.1f}s of narration) with {engine} -> {outdir}")


# ---- retime ------------------------------------------------------------------------------------

def remap_captions(data, old_bounds, new_bounds):
    """Move caption times with the beat they sit in (linear inside the beat)."""
    def mp(t):
        for (os_, oe), (ns, ne) in zip(old_bounds, new_bounds):
            if os_ - 1e-9 <= t <= oe + 1e-9:
                return ns + (t - os_) / (oe - os_) * (ne - ns)
        return t
    for c in data.get("captions") or []:
        c["start"], c["end"] = round(mp(c["start"]), 3), round(mp(c["end"]), 3)


def apply_bounds(data, new_lengths):
    old_bounds = [(b["start"], b["end"]) for b in data["beats"]]
    t, new_bounds = 0.0, []
    for b, ln in zip(data["beats"], new_lengths):
        new_bounds.append((round(t, 3), round(t + ln, 3)))
        t += ln
    for b, (s, e) in zip(data["beats"], new_bounds):
        b["start"], b["end"] = s, e
    remap_captions(data, old_bounds, new_bounds)
    return old_bounds, new_bounds


def write_beats(path, data, out, keep_orig=True):
    bad = beats.problems(data)
    if bad:
        die("retimed beats failed the check (a bug):\n  " + "\n  ".join(bad))
    path, out = Path(path), Path(out)
    if out == path and keep_orig:
        orig = path.with_name("beats.orig.json")
        if not orig.exists():
            shutil.copyfile(path, orig)
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def retime_from_voice(data, manifest, lead, tail, min_beat):
    lengths = []
    for b in data["beats"]:
        m = manifest["beats"].get(b["id"])
        if m:
            lengths.append(max(lead + m["seconds"] + tail, min_beat))
        else:
            lengths.append(b["end"] - b["start"])  # no vo line: keep the author's length
    return lengths


WORD = re.compile(r"[\w']+", re.UNICODE)


def words(text):
    return [w.lower() for w in WORD.findall(text)]


def transcript_words(tr):
    """whisper.cpp -oj JSON -> [(start_s, end_s)] per word, spread evenly across each segment."""
    spans = []
    for seg in tr.get("transcription", []):
        ws = words(seg.get("text", ""))
        if not ws:
            continue
        a, z = seg["offsets"]["from"] / 1000, seg["offsets"]["to"] / 1000
        step = (z - a) / len(ws)
        spans += [(a + i * step, a + (i + 1) * step) for i in range(len(ws))]
    return spans


def retime_from_take(data, tr, take_seconds, tail):
    """Beat boundaries from where the take says each line starts. Words are matched by position, so the
    take should read the vo lines in order; a different word count is scaled proportionally."""
    missing = [b["id"] for b in data["beats"] if not (b.get("vo") or "").strip()]
    if missing:
        die("retime --take needs a vo line on every beat; missing on " + ", ".join(missing))
    spans = transcript_words(tr)
    counts = [len(words(b["vo"])) for b in data["beats"]]
    if not spans or sum(counts) == 0:
        die("the transcript has no words to time the beats from")
    scale = len(spans) / sum(counts)
    first, idx = [], 0.0
    for c in counts:
        first.append(min(int(round(idx * scale)), len(spans) - 1))
        idx += c
    bounds = [0.0]
    for k in range(1, len(counts)):
        prev_end = spans[max(first[k] - 1, 0)][1]
        bounds.append(round((prev_end + spans[first[k]][0]) / 2, 3))
    bounds.append(round(max(spans[-1][1] + tail, take_seconds), 3))
    return [bounds[i + 1] - bounds[i] for i in range(len(counts))]


def run_whisper(take, model):
    exe = shutil.which("whisper-cli") or shutil.which("whisper-cpp")
    if not exe:
        die("whisper.cpp not found. Install it (brew install whisper-cpp) or pass --transcript <whisper -oj json>")
    if not model:
        die("pass --model <ggml model .bin> (or set WHISPER_MODEL) to transcribe the take")
    td = Path(tempfile.mkdtemp(prefix="voice-whisper-"))
    wav = td / "take16k.wav"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(take), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)])
    run([exe, "-m", model, "-f", str(wav), "-oj", "-of", str(td / "take")])
    return json.loads((td / "take.json").read_text(encoding="utf-8"))


def retime(args):
    data = beats.load(args.beats)
    if args.take:
        if args.transcript:
            tr = json.loads(Path(args.transcript).read_text(encoding="utf-8"))
        else:
            tr = run_whisper(args.take, args.model or os.environ.get("WHISPER_MODEL"))
        lengths = retime_from_take(data, tr, probe_seconds(args.take), args.tail)
    else:
        if not args.voice_dir:
            die("retime needs <voice-dir> (from `narrate`) or --take")
        mp = Path(args.voice_dir) / "voice.json"
        if not mp.exists():
            die(f"{mp} not found; run `voice.py narrate` first")
        manifest = json.loads(mp.read_text(encoding="utf-8"))
        stale = [b["id"] for b in data["beats"]
                 if b["id"] in manifest["beats"] and manifest["beats"][b["id"]]["text"] != (b.get("vo") or "").strip()]
        if stale:
            die("the vo line changed since narrating on " + ", ".join(stale) + "; run `narrate` again")
        lengths = retime_from_voice(data, manifest, args.lead, args.tail, args.min_beat)
    old, new = apply_bounds(data, lengths)
    write_beats(args.beats, data, args.out or args.beats)
    for b, o, n in zip(data["beats"], old, new):
        print(f"  {b['id']:<8} {o[0]:6.2f}-{o[1]:6.2f}  ->  {n[0]:6.2f}-{n[1]:6.2f}")
    print(f"ok {len(lengths)} beats, {new[-1][1]:.2f}s total (was {old[-1][1]:.2f}s) -> {args.out or args.beats}")


# ---- mix ---------------------------------------------------------------------------------------

def loudness_args(lufs):
    return f"loudnorm=I={lufs}:TP=-1.5:LRA=11"


def build_voice_track(clips, total, out):
    """Lay the per-beat clips (start_seconds, wav) on one silent 48 kHz mono timeline. Doing this in
    Python rather than with amix/adelay keeps the ffmpeg graph small and the result deterministic."""
    import wave
    rate, width = 48000, 2
    buf = bytearray(int(round(total * rate)) * width)
    end = 0
    for start, wav in clips:
        with wave.open(str(wav), "rb") as w:
            if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (rate, 1, width):
                die(f"{wav}: expected 48 kHz mono 16-bit (narrate writes this)")
            pcm = w.readframes(w.getnframes())
        at = int(round(start * rate)) * width
        if at < end:
            die(f"{Path(wav).name} overlaps the clip before it; run `voice.py retime`")
        buf[at:at + len(pcm)] = pcm[:max(len(buf) - at, 0)]
        end = at + len(pcm)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1), w.setsampwidth(width), w.setframerate(rate)
        w.writeframes(bytes(buf))


def build_graph(total, music_idx, music_gain):
    """Input 1 is the voice track (video is 0); music, if any, is `music_idx`.
    Returns (graph, label of the finished pre-loudness mix)."""
    parts = ["[1:a]aresample=48000,acompressor=threshold=0.1:ratio=3:attack=5:release=120:makeup=2[voice]"]  # tame peaks so loudnorm can reach the target
    if music_idx is None:
        return ";".join(parts), "voice"
    parts += [
        f"[{music_idx}:a]atrim=0:{total:.3f},volume={music_gain}[bed]",
        "[voice]asplit=2[v1][v2]",
        "[bed][v1]sidechaincompress=threshold=0.02:ratio=12:attack=20:release=600[duck]",
        "[duck][v2]amix=inputs=2:normalize=0:duration=first[premix]",
    ]
    return ";".join(parts), "premix"


def measure_loudness(inputs, graph, label, lufs):
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-nostats"] + inputs + [
        "-filter_complex", f"{graph};[{label}]{loudness_args(lufs)}:print_format=json[o]", "-map", "[o]", "-f", "null", "-"]
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", run(cmd).stderr, re.S)
    if not m:
        die("could not measure loudness")
    return json.loads(m.group(0))


def mix(args):
    data = beats.load(args.beats)
    total = beats.duration(data)
    with tempfile.TemporaryDirectory(prefix="voice-mix-") as td:
        if args.take:
            voice = Path(args.take)
        else:
            if not args.voice_dir:
                die("mix needs --voice-dir (from `narrate`) or --take")
            mp = Path(args.voice_dir) / "voice.json"
            if not mp.exists():
                die(f"{mp} not found; run `voice.py narrate` first")
            man = json.loads(mp.read_text(encoding="utf-8"))
            lead, clips, late = man.get("lead", LEAD), [], []
            for b in data["beats"]:
                m = man["beats"].get(b["id"])
                if m:
                    if b["start"] + lead + m["seconds"] > b["end"] + 0.05:
                        late.append(b["id"])
                    clips.append((b["start"] + lead, Path(args.voice_dir) / m["file"]))
            if not clips:
                die("no narration clips; run `voice.py narrate` first")
            if late:
                die("narration runs past its beat on " + ", ".join(late) + "; run `voice.py retime` first")
            voice = Path(td) / "voice-track.wav"
            build_voice_track(clips, total, voice)
        _mix(args, total, voice)


def _mix(args, total, voice):
    inputs = ["-i", str(args.video), "-i", str(voice)]
    music_idx = None
    if args.music:
        inputs += ["-stream_loop", "-1", "-i", str(args.music)]
        music_idx = 2
    graph, label = build_graph(total, music_idx, args.music_gain)
    meas = measure_loudness(inputs, graph, label, args.lufs)
    # Output is always stereo (-ac 2): some ffmpeg builds spin forever encoding a mono mix to AAC at 192k.
    norm = (f"{loudness_args(args.lufs)}:measured_I={meas['input_i']}:measured_TP={meas['input_tp']}:"
            f"measured_LRA={meas['input_lra']}:measured_thresh={meas['input_thresh']}:"
            f"offset={meas['target_offset']}:linear=true")
    out = Path(args.out)
    tmp = out.with_name(out.stem + ".part" + out.suffix)
    run(["ffmpeg", "-nostdin", "-y", "-v", "error"] + inputs + [
        "-filter_complex", f"{graph};[{label}]{norm}[aout]", "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-t", f"{total:.3f}",
        "-movflags", "+faststart", str(tmp)])
    os.replace(tmp, out)
    print(f"ok {out} ({total:.1f}s, voice{' + music' if args.music else ''}, target {args.lufs} LUFS; "
          f"was {meas['input_i']} before normalising)")


# ---- cli ---------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    n = sub.add_parser("narrate")
    n.add_argument("beats"), n.add_argument("voice_dir")
    n.add_argument("--engine", default="auto", choices=["auto", "say", "espeak", "piper", "cmd"])
    n.add_argument("--voice"), n.add_argument("--rate", type=int), n.add_argument("--engine-cmd")
    n.add_argument("--lead", type=float, default=LEAD), n.add_argument("--tail", type=float, default=TAIL)
    n.set_defaults(fn=narrate)

    r = sub.add_parser("retime")
    r.add_argument("beats"), r.add_argument("voice_dir", nargs="?")
    r.add_argument("--take"), r.add_argument("--transcript"), r.add_argument("--model")
    r.add_argument("--lead", type=float, default=LEAD), r.add_argument("--tail", type=float, default=TAIL)
    r.add_argument("--min-beat", type=float, default=MIN_BEAT), r.add_argument("--out")
    r.set_defaults(fn=retime)

    m = sub.add_parser("mix")
    m.add_argument("video"), m.add_argument("beats"), m.add_argument("out")
    m.add_argument("--voice-dir"), m.add_argument("--take"), m.add_argument("--music")
    m.add_argument("--music-gain", type=float, default=0.35), m.add_argument("--lufs", type=float, default=-14.0)
    m.set_defaults(fn=mix)

    a = ap.parse_args(argv)
    try:
        a.fn(a)
    except beats.BeatsError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
