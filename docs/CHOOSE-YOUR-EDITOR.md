# Choose your editor

`video-basic` gives you an MP4 and needs no editor. `video-pro` gives you a layered timeline, and you open it in a video editor to record yourself over it and re-cut. Pick the editor you already have, or use this page to choose one.

**In short:** use CapCut if you want the easier editor. Use DaVinci Resolve if you want captions you can retype.

| | DaVinci Resolve | CapCut | Final Cut Pro |
|---|---|---|---|
| Guide | [Editing in DaVinci Resolve](EDITING-PRO.md) | [Editing in CapCut](EDITING-CAPCUT.md) | [Editing in Final Cut Pro](EDITING-FCP.md) |
| Timeline file to import | `<project>-<kind>.fcpxml` | `<project>-<kind>-capcut.fcpxml` (make it with `make_fcpxml.py --capcut`) | `<project>-<kind>.fcpxml` |
| How transparent layers arrive | PNG sequences, with transparency kept | `.mov` files (PNG in a QuickTime container), because CapCut shows a PNG sequence as one still | Unknown: may be stills or moving clips |
| Retype a caption | Yes, with the Fusion title template | No: captions are pictures. Re-render one, or replace it with a CapCut text layer | No: captions are pictures. Replace one with a Final Cut title |
| Tested | Yes, Resolve 21 | Yes, CapCut 9.9 on macOS | **No, not tested yet** |
| Cost | Free version is enough | See CapCut's own pricing | Paid, macOS only |

## How to choose

- **You want the easiest editor:** CapCut. The setup is one extra command and a media-relink step on import.
- **You want to retype captions:** Resolve. Install the Fusion title template once and edit the text in the Inspector.
- **You already own Final Cut Pro:** try the guide, and expect to work some things out yourself. Nothing in it has been tested.

The Fusion title template is a Resolve feature, so it isn't available in CapCut or Final Cut Pro.
