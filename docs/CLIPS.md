# Clips and B-roll

`clips.json` lists the footage a video cuts in, where each clip came from and under what licence. `clips.py` checks it, cuts each clip to an exact range, and the render refuses footage you may not use. It needs ffmpeg and nothing else: no outside service and no key.

The on-screen overlay that shows a clip (full-bleed or inset, with its credit and licence) is the `clip` overlay of the [overlay styles](OVERLAY-STYLES.md#clips-and-source-cards). This page covers the manifest and the trimmed files that overlay reads: its `credit` and `licence` come from here, and it refuses to render a clip with no credit.

## The manifest

Put `clips.json` next to `beats.json`, and the clip files wherever you like, written relative to it:

```json
{
  "version": 1,
  "clips": [
    {
      "id": "server-hall",
      "file": "clips/server-hall.mp4",
      "in": 2.0,
      "out": 7.5,
      "source": "local",
      "licence": "own",
      "attribution_required": false,
      "credit": "",
      "keep_audio": false
    }
  ]
}
```

Required: `id` (unique), `file`, `in`, `out` (seconds in the source), `source` and `licence`. The rest record provenance: `original_url`, `creator`, `creator_url`, `credit` (the line shown on screen), `licence_url`, `attribution_required`, `fetched_at`, `sha256` (of the source file; when set, a changed file is refused), `keep_audio` and `notes`. The shape is `skills/video-basic/scripts/clips.schema.json`.

`source` is one of `local`, `pexels`, `pixabay`, `wikimedia`, `archive`, `nasa`, `url`.

`licence` is one of `own`, `Pexels`, `Pixabay`, `CC0`, `PD`, `US-Gov`, `CC-BY-<version>` (for example `CC-BY-4.0`), `CC-BY-SA-<version>`, `fair-use-claim` or `unknown`. No tool ever writes `fair-use-claim`: whether a clip is fair use is the owner's call for each video, so you set it by hand. This is not legal advice.

## Check

```bash
video-ai clips check clips.json          # or: python3 clips.py check clips.json
```

It fails when a file is missing, `out` is not after `in`, `out` is past the end of the source (read with ffprobe), the licence is `unknown`, the licence is `CC-BY-SA-*` without `--allow-sharealike`, or `attribution_required` is true and `credit` is empty. It warns, without failing, when a clip runs under 3 s or over 10 s.

## Render gate

`render.py video` runs the same check on a `clips.json` next to the page and stops before filming if it fails. Share-alike clips need `--allow-sharealike`, because they can bind the whole video to the same licence.

## Trim

```bash
video-ai clips trim clips.json --size 1920x1080 --fps 30 [--id server-hall]
```

Each clip is re-encoded, because stream copy (`-c copy`) starts at the previous keyframe and is not frame-accurate. It is scaled and cropped to the project size, put on the project frame rate (which also fixes variable-frame-rate phone footage), and loses its audio unless `keep_audio` is true. The command prints the path of each trimmed file.

Trims go to `clips/.cache/`, keyed by the source's sha256, `in`, `out`, size, fps and `keep_audio`, so an unchanged clip is not encoded again. Clip media and the cache are gitignored; commit `clips.json`.
