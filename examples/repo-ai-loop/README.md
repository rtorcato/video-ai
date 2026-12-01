# repo-ai: label an issue, get a reviewed PR (video-pro + a 9:16 cut)

A 59-second explainer for [repo-ai](https://github.com/rtorcato/repo-ai) in the **Prompt** look (JetBrains Mono, flat panels, one mint accent, hard cuts), made two ways from the same story:

| Folder | Skill | Output |
|---|---|---|
| `pro/` | video-pro, with video-voice, video-capture and subtitle-ready `vo` lines | a layered DaVinci Resolve package: FCPXML, separate camera, graphics and caption layers, a flat preview |
| `short/` | video-basic (Prompt style), 1080x1920 | a 26-second vertical MP4 with burned-in captions, `subs.srt` and `subs.vtt`, and narration |

Rendered media isn't committed. `make.sh` builds both in a scratch folder.

## What is real

- **The CLI is filmed, not drawn.** `video-capture` ran `npx @rtorcato/repo-ai --version` (3.11.0 on 2026-12-01) and `npx @rtorcato/repo-ai loop tier --help` in an empty folder and replays the real output.
- **The docs site is filmed.** `video-capture` scrolled <https://docs.torcato.dev/repo-ai/> and its [AI Loop page](https://docs.torcato.dev/repo-ai/docs/ai-loop) on the same day.
- **Every claim comes from public repo-ai material** (checked 2026-12-01, repo-ai 3.11.0):

| Beat | What it says | Source |
|---|---|---|
| Hook, hero, loop | An `ai-ready` issue is implemented in its own git worktree, a PR is opened, two agents review it, a human merges | [README](https://github.com/rtorcato/repo-ai#readme): "a label-driven loop that takes an `ai-ready` GitHub issue, implements it in its own git worktree, opens a PR, has two agents review it, and hands it to a human to merge" |
| Hero, outro | `npx @rtorcato/repo-ai setup` onboards a repo; Claude Code only for now | README, *Set up* and *Requirements* |
| CLI | `loop tier` chooses the review tier from the PR diff: `both` (docs-only) or `split` | `loop tier --help` and README, *Commands* |
| Labels | `ai-ready`, `ai-wip`, `ai-review`, `ai-ok-code` / `ai-ok-sec`, `merge-ready` ("waiting on a human"); a claim label stuck for 45 minutes means a dead agent | [AI Loop docs](https://docs.torcato.dev/repo-ai/docs/ai-loop), labels table and *What you'll see on a PR* |
| Outro | Agents run unattended and spend your credits; set spend limits | README, *Costs and liability* |

## What is a placeholder

- The camera is the video-pro **A-roll placeholder** with a "SAY THIS" box. Record your own take and swap it in (`pro/` follows video-pro's SKILL.md).
- The issue #42 and PR #43 in the hook are an illustration, labelled "sample repo" on screen, not real issues.
- The narration is synthetic: macOS `say` with its default voice, timed with `voice.py retime`. The committed `beats.json` timings match that voice; re-run `narrate` and `retime` for another.
- The `short/` outro's "starred" line is the template's mock output, not a real star.
- The repo-ai icon in the hero is `brand/favicon-512.png` from the repo-ai repo.

## Render

```sh
bash make.sh /path/to/scratch
```

It needs Python 3 with `playwright`, Chrome (or `CHROME=/path/to/chrome`), ffmpeg and a local voice. The full `pro` render takes several minutes. Import `pkg/repo-ai-explainer.fcpxml` in DaVinci Resolve (File, Import, Timeline).
