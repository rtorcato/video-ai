# Kinetic type (video-basic)

A 20-second, silent 16:9 video built from the recipes in [`motion.md`](../../skills/video-basic/references/motion.md). It is one page: every frame is drawn from its time by `render(t)`.

Everything on screen is drawn in the page, and the fonts are the vendored Inter Tight and Playfair Display (both SIL OFL). "Your Name" and "YOUR PROJECT" are placeholders, the chart is labelled sample data, and the speaker is a drawn stand-in.

| Seconds | Scene | Recipes |
|---|---|---|
| 0 to 5 | Words beside the speaker, wide then close | Type-on with a sticker; talking head |
| 5 to 9.3 | Two inputs make one video | Numbered pills and dotted lines; grid slide |
| 9.3 to 13.2 | One chart | Pixel-block dissolve; white cards |
| 13.2 to 16.4 | Three counters over a drawn sky | White cards |
| 16.4 to 20 | A follow button and a pointer | Type-on with a sticker |

## Render

```sh
python3 ../../skills/video-basic/scripts/render.py --offline sheet index.html 0.9 3.9 8.6 11.5 15.4 19.4   # look first
python3 ../../skills/video-basic/scripts/render.py --offline video index.html out.mp4
```

Needs Python 3 with `playwright`, and ffmpeg. The page is 16:9 only.
