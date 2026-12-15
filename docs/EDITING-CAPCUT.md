# Editing a video-pro video in CapCut

A video-pro package can also be edited in CapCut desktop. CapCut imports the same FCPXML timeline as Resolve, but it can't read the PNG sequences Resolve uses for transparent layers, so you make a CapCut version of the timeline first. Tested with CapCut 9.9 on macOS.

## 1. Make the CapCut timeline

From the package's `source/` folder, on the machine that has the package's media:

```bash
python3 make_fcpxml.py --capcut "<absolute package path on the editing machine>"
```

This writes `<project>-<kind>-capcut.fcpxml` next to the Resolve timeline. It also turns every PNG sequence into a `.mov` beside it (`media/graphics/b<n>-<slug>.mov`, `media/captions/c<n>.mov`). The first run takes under a minute for a 60s video. Later runs only re-render a `.mov` whose frames changed.

Why the extra files:

- **CapCut imports a PNG sequence as one still.** It shows only the first frame, so hooks, outros and captions sit frozen or blank. A `.mov` plays.
- **The `.mov` files are PNG in a QuickTime container.** CapCut keeps their transparency. ProRes 4444 made by ffmpeg is not used because CapCut shows its transparent areas as solid black, covering the camera.

The `.mov` files are larger than MP4s (about 60 MB for a 60s explainer's overlays). Resolve keeps using the PNG sequences and the plain `.fcpxml`; nothing there changes.

## 2. Import it

1. Open a project in CapCut.
2. File → Import → Timeline, and choose `<project>-<kind>-capcut.fcpxml`.
3. CapCut may say it **couldn't find some of the media files**, even though they are where the timeline says. On macOS CapCut can only open files you pick in its own file dialog. Click **Link media**, keep **Link media when selecting a folder** ticked, and pick the first file it asks for (`media/camera/a-roll-placeholder.mp4`). CapCut usually finds the rest from there. If it asks again, pick the file it names.
4. The timeline appears in the media panel under **Timeline**. Click its **+** to put it on the track. It arrives as one compound clip; right-click it and choose **Undo compound clip** to get the separate camera, graphics and caption layers.

## 3. Check it

Play it, don't scrub: CapCut's viewer doesn't always redraw while you drag the playhead. The camera should show through the window in every pip beat, and the hook, outro and caption pills should move.

## Known limits

- The caption pills are pictures, as in Resolve. To change a caption's words, re-render it, or replace it with a CapCut text layer.
- If you move the package, re-run `make_fcpxml.py --capcut` with the new path, or relink in CapCut.
