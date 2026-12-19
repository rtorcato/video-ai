# Editing a video-pro video in Final Cut Pro

> **Not tested yet.** We have never opened a video-pro package in Final Cut Pro. Everything below comes from Apple's documentation and from how the FCPXML is built. Where we don't know what happens, this page says so. If you try it, tell us what you find. For editors we have tested, see [Choose your editor](CHOOSE-YOUR-EDITOR.md).

A video-pro package writes an FCPXML timeline (version 1.9) plus separate clips for the camera, the graphics and the captions. Final Cut Pro imports FCPXML, so in principle the same timeline opens there.

## 1. Import the timeline

Apple's steps, from [Use XML to transfer projects](https://support.apple.com/guide/final-cut-pro/use-xml-to-transfer-projects-verdbd66ae/mac):

1. In Final Cut Pro, choose File → Import → XML.
2. Pick the `.fcpxml` in the package folder (the plain one, not the `-capcut` one) and click Import.

Final Cut Pro then creates the clips, event and project from the file.

## 2. Where the media paths point

The FCPXML stores **absolute paths** to the media. If you move or copy the package, the timeline points at the old location. Either re-run `python3 make_fcpxml.py "<new absolute path of the package>"` from the package's `source/` folder and import the new file, or relink the clips in Final Cut Pro. Apple's page on [relinking clips to media files](https://support.apple.com/guide/final-cut-pro/relink-clips-to-media-files-ver26f5c8c9/mac) covers the second way.

## 3. Swap in your recording

The camera track holds a placeholder clip (`a-roll-placeholder`) that shows the line to say for each beat. We haven't tested the swap in Final Cut Pro. Apple's relink page above is the closest documented route: relink the placeholder to your recording. Whether every cut keeps its position and scale afterwards is unknown.

Keep your face centred. In the window beats the camera is scaled to 0.9, and the window shows roughly the middle of the source frame.

## What we don't know

- **Whether the PNG sequences import as moving clips or as stills.** The hook, outro and caption layers are PNG sequences. CapCut imports them as a single still, which is why the CapCut guide makes `.mov` files. Final Cut Pro may do either. If the graphics sit frozen, use the CapCut timeline (`make_fcpxml.py --capcut`), which uses `.mov` files instead; whether that file imports cleanly in Final Cut Pro is also untested.
- **Whether transparency is kept** on those layers.
- **Whether the `SAY:` markers** on each beat arrive as markers.
- **Whether FCPXML 1.9 imports without a prompt.** Apple's page doesn't list the versions Final Cut Pro accepts for import.

## Resolve-only features

The Fusion title template (`Yellow Pill`) is DaVinci Resolve only. In Final Cut Pro the caption pills stay pictures, so you can't retype them. Replace one with a Final Cut title if you need to change the words.

## Other editors

- [Editing in DaVinci Resolve](EDITING-PRO.md): tested.
- [Editing in CapCut](EDITING-CAPCUT.md): tested.
