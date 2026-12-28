# A video with only the AI plan you already have

This is the default path, and it needs no paid video credits. Your agent writes the page, `render.py` films it on your machine, and anything realistic comes from your own camera. Your plan's usual usage limits still apply.

## What you can make

| You want | How |
|---|---|
| Titles, cards, terminals, charts, diagrams, motion | The page itself: [`SKILL.md`](../SKILL.md), [`style.md`](style.md), [`motion.md`](motion.md) |
| Yourself talking | Film it, then `render.py compose` puts the take in the camera box |
| Your software as it really looks | The **video-capture** skill |
| Narration | The **video-voice** skill: a local voice, or your own recording |
| Captions and subtitles | `render.py subs` and `--captions` |
| Motion graphics over your footage | The `overlays` and `overlay-styles` templates |
| Footage and stills from elsewhere | `clips.json`: see [Clips and B-roll](../../../docs/CLIPS.md) |

## What it can't do

- **Make realistic footage or pictures.** The skill draws with HTML. A shot of a place, a person or an object has to come from your camera, a licensed source, or an AI tool you run yourself.
- **Make an avatar of you.** Film yourself. A phone on a stand by a window is enough to start.
- **Fix a bad take.** It can cut around it, caption it and cover parts with graphics. It can't change your words or your face.
- **Supply music.** Bring a track you are allowed to use.

If a scene can be drawn (a diagram, a mock screen, a number that counts up), draw it. It is sharper than a generated clip, and you can change it later.

## What your plan may add

Some plans can also make a still or a short clip. You make it in their app, download it and hand it to the skill. **Checked 28 December 2026.** Plans change often, so follow the link before you rely on a row.

| You have | Stills | Video |
|---|---|---|
| ChatGPT | [Every plan, in the supported countries](https://help.openai.com/en/articles/11084440). In Codex, [not on Free](https://learn.chatgpt.com/docs/pricing), and an image turn uses 3-5 times the allowance of a similar turn without one | We found none. [Sora was discontinued](https://help.openai.com/en/articles/20001152-what-to-know-about-the-sora-discontinuation) (app April 2026, API September 2026) |
| A Google account or Google AI plan | [Google AI plans include image generation](https://one.google.com/about/google-ai-plans/) | [Google Flow](https://support.google.com/flow/answer/16526234), with or without a plan. See below |
| Claude | We found no image generator | [Claude Motion](https://support.claude.com/en/articles/17454997-get-started-with-claude-motion), on Team and Enterprise only, exports animation as MP4 or GIF. It makes no realistic footage or people |

Other assistants aren't covered here. Check their own plan pages.

### Google Flow

From [Google's credits page](https://support.google.com/flow/answer/16526234):

- You get 50 credits a day, with or without a subscription. They don't carry over. Paid plans add monthly credits.
- Omni Flash 1.2 costs 1 credit a second at 360p and 3 at 720p, up to 10 seconds. So a day covers one 10 s clip at 720p (30) and two 10 s drafts at 360p (20).
- Without a subscription you may not be able to make video at peak times, roughly 2 to 5 PM UTC.
- Flow is [for ages 18 and up, in listed countries](https://support.google.com/flow/answer/16353544).

### Before you publish a generated file

- **Rights.** OpenAI's [terms](https://openai.com/policies/terms-of-use/) say you own the output, as between you and OpenAI. Google's [terms](https://policies.google.com/terms) say it won't claim ownership. We found no Google page about commercial use of Flow clips. Read the terms for your use; this is not legal advice.
- **Disclosure.** YouTube asks you to [disclose realistic generated content](https://support.google.com/youtube/answer/14328491). The publish kit reminds you.

## Bring the files in

1. Download the file and put it in `clips/` next to `beats.json`.
2. List it in `clips.json`:

```json
{
  "version": 1,
  "clips": [
    {
      "id": "harbour",
      "file": "clips/harbour.mp4",
      "in": 0,
      "out": 5,
      "source": "generated",
      "tool": "Google Flow",
      "model": "Omni Flash 1.2",
      "prompt": "slow push in on a harbour at dawn",
      "licence": "own",
      "credit": "Generated with Google Flow"
    }
  ]
}
```

3. Check it, then cut it to the project's size:

```bash
python3 clips.py check clips.json
python3 clips.py trim clips.json --size 1920x1080 --fps 30
```

4. Show it with the `clip` overlay: see [Overlay styles](../../../docs/OVERLAY-STYLES.md#clips-and-source-cards).

A still works the same way: `out` is how many seconds it shows. For your own footage use `"source": "local"` and leave out `tool`, `model` and `prompt`.

## Brief your agent

The better the brief, the fewer renders. Give it four things.

1. **The raw take.** The file, which parts are good, and whether subtitles are already burned in.
2. **The script.** One idea per line, about 2.5 words a second. No script yet? Ask for one and read it aloud before anything is built.
3. **A rough sketch.** Boxes on paper are enough: where you are, where the text goes, what each scene shows. Photograph it, if your agent reads images.
4. **References, and what to borrow from each.** "Make it like this" is too vague. Name one or two things per reference: the pace, the layout, the type, the colour, how scenes change. Borrow how it works, not its footage, words, music or brand: see [Copy a style](../../../docs/COPY-A-STYLE.md).

Copy this and fill it in:

```text
Make a <length> video about <project> for <audience>, <16:9 or 9:16>.
Use only what renders on this machine and the files I list. Don't spend any credits.
Take: <file>. Use <times>. Subtitles burned in: <yes/no>.
Script: <paste, or "draft it first and wait for my OK">.
Sketch: <file>.
References: <link or file>: borrow <what>. <link or file>: borrow <what>.
Other files: <clips, stills, logo, music>, each with where it came from.
Show me stills before the full render.
```
