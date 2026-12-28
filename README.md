<!-- brand-kit:banner:start -->
<picture>
  <source media="(max-width: 640px) and (prefers-color-scheme: light)" srcset="./brand/banner-mobile-light.png">
  <source media="(max-width: 640px)" srcset="./brand/banner-mobile.png">
  <source media="(prefers-color-scheme: light)" srcset="./brand/banner-light.png">
  <img src="./brand/banner.png" alt="Explainer videos from HTML, rendered by your agent." width="1600">
</picture>
<!-- brand-kit:banner:end -->

# video-ai

[<img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy me a coffee" height="40">](https://buymeacoffee.com/rtorcato)

Agent skills for making explainer and showcase videos for software projects: talking head + animated UI cards, the style of popular AI-tools YouTube channels. Built for Claude, works with any agent that reads `SKILL.md` skills.

![Preview: a window beat from the torcato.dev showcase](docs/preview.gif)

Everything renders from HTML with headless Chrome and ffmpeg. No Remotion license, no Adobe.

There are two ways to make a video:

- **With the AI plan you already have** (the default). No paid video credits: see [a video without paid credits](skills/video-basic/references/no-credits.md).
- **With Higgsfield credits** (optional). A few generated shots for what HTML can't draw, each priced and approved by you first: see [`video-generate`](skills/video-generate/SKILL.md).

## Skills

| Skill | What you get | Edit it in |
|---|---|---|
| [`video-basic`](skills/video-basic/SKILL.md) | One finished MP4 from a single HTML page | The HTML, then re-render |
| [`video-pro`](skills/video-pro/SKILL.md) | A layered timeline (FCPXML) for **DaVinci Resolve or CapCut**: camera, graphics and caption tracks, a marker with the line to say on every beat, and Fusion title templates (Resolve only) for editable text | DaVinci Resolve (free) or CapCut |
| [`video-capture`](skills/video-capture/SKILL.md) | Film the real web UI (Playwright) and real terminal output as clips and frame sequences a card can show | Nothing extra (Playwright, ffmpeg) |
| [`video-voice`](skills/video-voice/SKILL.md) | Narration for either skill: local voice (or your own take), beats retimed to the spoken words, ducked music, about -14 LUFS | Nothing extra (ffmpeg) |
| [`video-generate`](skills/video-generate/SKILL.md) | **Optional.** A clip or a still made with your own Higgsfield credits. It shows the price and waits for your yes before every generation | Your Higgsfield account and its CLI |

Already on Remotion? An optional script exports a finished page as a Remotion project; see [`docs/REMOTION.md`](docs/REMOTION.md). The skills themselves never need Remotion.

## Install

Claude Code plugin:

```text
/plugin marketplace add rtorcato/video-ai
/plugin install video-ai@video-ai
```

Any agent that reads `SKILL.md` skills:

```bash
npx skills add https://github.com/rtorcato/video-ai
```

Or copy a folder from `skills/` into your agent's skills directory (for Claude Code: `~/.claude/skills/`). On claude.ai, zip a skill folder and upload it in the skills settings.

video-ai has no version numbers: an install gets what's on `main`. [How to update each install method](https://docs.torcato.dev/video-ai/docs/install#update).

What the skills need on your machine:

- Python 3 and Playwright: `pip install playwright && playwright install chromium` (or let it use your installed Google Chrome)
- ffmpeg (`brew install ffmpeg`)
- For `video-generate` only: a paid Higgsfield plan and the [official CLI](https://github.com/higgsfield-ai/cli), installed and logged in by you
- For `video-pro`: [DaVinci Resolve](https://www.blackmagicdesign.com/products/davinciresolve) (the free version is enough) or CapCut. Not sure which? See [Choose your editor](docs/CHOOSE-YOUR-EDITOR.md)

## Optional: the `video-ai` command

One command that lists and runs every script, and checks your machine before you render. It only forwards to the scripts in `skills/`, with their own arguments. The skills never need it: every `SKILL.md` works from a copied folder with no CLI installed.

```bash
uv tool install git+https://github.com/rtorcato/video-ai   # or: pipx install git+https://github.com/rtorcato/video-ai
video-ai --help       # every subcommand, grouped by skill
video-ai doctor       # Python, ffmpeg, Playwright, Chromium or Chrome; prints a fix for each missing one, exits 1 if any are
video-ai render --size 1920x1080 video page.html out.mp4
video-ai voice narrate beats.json voice/
video-ai capture web http://localhost:3000 clips/app
```

From a checkout, `uv tool install .` does the same.

## How it works

1. The agent reads your project (README, docs, brand folder) and writes a script as **beats**: one idea per scene, with the line you'll say.
2. It builds one HTML page whose `render(t)` draws any moment of the video as a pure function of time.
3. Playwright films the page frame by frame and pipes it into ffmpeg.
4. `video-pro` renders each layer separately (camera placeholder, graphics with a transparent window, captions) and writes an FCPXML timeline that DaVinci Resolve or CapCut imports with every cut, position and scale in place.

Then you record yourself reading `SCRIPT.md`, swap your take in for the placeholder (Replace Clip), and edit like any other project in your editor.

## Styles

Pick a look per video. The default is the gradient-and-white-cards style in the preview above. Six more ship as `video-basic` templates in [`skills/video-basic/templates/<style>/`](skills/video-basic/templates/), each with dark and light themes and `brand.json` support. Ledger, Prompt and Orbit render the same sample beats; Market carries its own finance sample. Details are in [the style guide](skills/video-basic/references/style.md#styles). To add your own, see [Adding a new style](docs/ADD-A-STYLE.md). For real footage there are also themed [overlay styles](docs/OVERLAY-STYLES.md) (caption with waveform, screen inset, lower third, diagram, chapter title, and credited clips and highlighted source cards).

<table>
<tr>
<td width="50%" valign="top"><a href="https://media.torcato.dev/video-ai/styles/ledger-dark.mp4"><img src="docs/styles/ledger.gif" alt="Ledger style preview"></a><br><b>Ledger</b>: flat editorial<br>Tutorials, walkthroughs, explainers<br>Full video: <a href="https://media.torcato.dev/video-ai/styles/ledger-dark.mp4">dark</a> · <a href="https://media.torcato.dev/video-ai/styles/ledger-light.mp4">light</a></td>
<td width="50%" valign="top"><a href="https://media.torcato.dev/video-ai/styles/prompt-dark.mp4"><img src="docs/styles/prompt.gif" alt="Prompt style preview"></a><br><b>Prompt</b>: terminal-first<br>CLI tools, release notes, changelogs<br>Full video: <a href="https://media.torcato.dev/video-ai/styles/prompt-dark.mp4">dark</a> · <a href="https://media.torcato.dev/video-ai/styles/prompt-light.mp4">light</a></td>
</tr>
<tr>
<td width="50%" valign="top"><a href="https://media.torcato.dev/video-ai/styles/walkthrough-dark.mp4"><img src="docs/styles/walkthrough.gif" alt="Walkthrough style preview"></a><br><b>Walkthrough</b>: step-by-step how-to<br>Settings guides, setup videos, one action per step<br>Full video: <a href="https://media.torcato.dev/video-ai/styles/walkthrough-dark.mp4">dark</a> · <a href="https://media.torcato.dev/video-ai/styles/walkthrough-light.mp4">light</a></td>
<td width="50%" valign="top"><a href="https://media.torcato.dev/video-ai/styles/gameshow-dark.mp4"><img src="docs/styles/gameshow.gif" alt="Gameshow style preview"></a><br><b>Gameshow</b>: quiz-show explainer<br>30–60s quizzes and myth-busters, one question per feature<br>Full video: <a href="https://media.torcato.dev/video-ai/styles/gameshow-dark.mp4">dark</a> · <a href="https://media.torcato.dev/video-ai/styles/gameshow-light.mp4">light</a></td>
</tr>
<tr>
<td width="50%" valign="top"><a href="https://media.torcato.dev/video-ai/styles/orbit-dark.mp4"><img src="docs/styles/orbit.gif" alt="Orbit style preview"></a><br><b>Orbit</b>: space mission control<br>Launches, feature drops and explainers for a younger audience, one stage per step<br>Full video: <a href="https://media.torcato.dev/video-ai/styles/orbit-dark.mp4">dark</a> · <a href="https://media.torcato.dev/video-ai/styles/orbit-light.mp4">light</a></td>
<td width="50%" valign="top"><a href="https://media.torcato.dev/video-ai/styles/market-dark.mp4"><img src="docs/styles/market.gif" alt="Market style preview"></a><br><b>Market</b>: finance desk, three hosts<br>Market recaps, earnings breakdowns and money explainers, with live charts and a ticker on every beat<br>Full video: <a href="https://media.torcato.dev/video-ai/styles/market-dark.mp4">dark</a> · <a href="https://media.torcato.dev/video-ai/styles/market-light.mp4">light</a></td>
</tr>
</table>

Click a preview to play the full MP4 (dark and light themes are hosted outside the repo). The loops are 4 seconds of each style's dark theme.

## Editing your video

- **video-basic:** you edit the HTML and re-render; the MP4 can't be opened back up. See [Editing a video-basic video](docs/EDITING-BASIC.md).
- **video-pro:** you edit the timeline in DaVinci Resolve or CapCut. Not sure which? See [Choose your editor](docs/CHOOSE-YOUR-EDITOR.md). Guides: [Resolve](docs/EDITING-PRO.md), [CapCut](docs/EDITING-CAPCUT.md). Final Cut Pro is untested: [Editing in Final Cut Pro](docs/EDITING-FCP.md).

## Review a render

`python3 render.py review index.html --open` writes one offline HTML page: the sources and every step with its `check` result, the render and a frame per beat with a safe-area overlay (16:9 and 9:16), and the beats, voice-over lines and captions on one timeline. Click a beat or a caption, type what should change, and **Copy the instruction** builds one prompt (which `beats.json` to edit, which items, and the commands that re-render and re-check both sizes) to paste back into the agent. Ask your agent to "open the review page" after a render. See [Review page](https://docs.torcato.dev/video-ai/docs/review-page).

## Copy a style you like

Want your video to look like a channel you admire? [Copy a style from a video you like](docs/COPY-A-STYLE.md) turns your notes into a `brand.json`, a style brief and a prompt, and says what you can and can't borrow.

## Your brand

The skills use your project's own brand when they find one (`brand/`, `DESIGN.md`, logo, mascot). To set it explicitly, add a `brand.json` (colours, fonts, logo, mascot); see [the style guide](skills/video-basic/references/style.md#brand).

## Examples

[`examples/`](examples/) has the sources of real videos made with these skills: a homelab-nut explainer (pro), an iPhone theft-protection how-to (basic, Walkthrough style), a repo-ai explainer with voice, subtitles, real captures and a 9:16 cut (pro + basic, Prompt look) and a brand-kit explainer at 16:9 and 9:16 (basic, Ledger style). The video-pro starter template is the [torcato.dev](https://torcato.dev) showcase.

## DaVinci Resolve gotchas

The ones that cost hours: Resolve ignores alpha in ffmpeg-made ProRes 4444 (so transparent layers ship as PNG sequences), it can't be handed a `.drp` from outside (import the FCPXML, then File → Export Project), and timeline thumbnails show alpha as black. More in [`resolve.md`](skills/video-pro/references/resolve.md).

## License

[MIT](LICENSE). The example mascots and brand images belong to their projects; use your own in your videos.
