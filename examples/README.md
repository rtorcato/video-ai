# Examples

Sources only: rendered media isn't committed. Each folder renders with the matching skill's scripts.

| Folder | Skill | Render |
|---|---|---|
| `homelab-nut/` | video-pro | copy `../../skills/video-pro/scripts/*.py` and `beats.schema.json` in, then `python3 render.py all` |
| `repo-ai-loop/` | video-pro (Prompt look) + video-basic 9:16 | `bash make.sh <scratch-dir>`; voice, subtitles, real CLI and docs-site captures |
| `brand-kit/` | video-basic (Ledger), 16:9 + 9:16 | `bash make.sh <scratch-dir>`; voice, subtitles, real generated brand files |
| `iphone-theft-protection/` | video-basic (Walkthrough) | inside the folder: `python3 ../../skills/video-basic/scripts/render.py video index.html out.mp4` |
| `kinetic-type/` | video-basic, motion recipes | inside the folder: `python3 ../../skills/video-basic/scripts/render.py --offline video index.html out.mp4` |
| `generated-clips/` | video-basic (overlay styles) | the same command; `clips.json` with `source: "generated"` entries and drawn stand-in stills |

The mascots in `homelab-nut/` belong to [homelab-nut](https://github.com/rtorcato/homelab-nut).
