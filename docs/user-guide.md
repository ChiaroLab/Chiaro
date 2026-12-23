# User guide

How to install and use Chiaro with the features available today.

## What you can do today

- Open a JPEG, PNG, or TIFF image
- Preview with fit-to-window, 100% zoom, zoom-to-cursor, and pan
- Adjust light, color, detail and geometry with sliders, and crop to a preset
- Compare before and after, side by side or by holding `\`
- Export to JPEG, PNG, or TIFF (with a JPEG quality slider)

The AI checklist on the left is shown, but **Analyze photo** is not available
yet.

## Requirements

- Python 3.15 or newer
- [uv](https://docs.astral.sh/uv/) for install and run
- A desktop environment with a display (this is a Qt app)

## Install and launch

From the repository root:

```bash
uv sync
uv run photoai
```

The window title is **Chiaro**. Until you open a file, the center
canvas shows a drop zone.

## Open an image

1. Click **Open** in the top bar, click the drop zone, or drag a photo onto the
   window.
2. Pick a JPEG (`.jpg` / `.jpeg`), PNG (`.png`), or TIFF (`.tif` / `.tiff`).
3. The image loads in the background; Open and Export stay disabled until loading
   finishes.

EXIF orientation is applied on load so the preview matches how the camera
intended the photo to be shown.

**Shortcut:** Ctrl+O (Cmd+O on macOS).

## Preview

After open, a downscaled preview is rendered in the background and shown on the
canvas (fit-to-window by default).

- **Fit** (top bar, Ctrl+0 / Cmd+0): scale to fit; resizing the window keeps the
  fit until you zoom or pan.
- **100%** (top bar, Ctrl+1 / Cmd+1): one image pixel per screen pixel.
- **− / +** (top bar): step through 25%, 50%, 100%, 200% and 400%.
- **Mouse wheel**: zoom toward the cursor.
- **Space + drag**: pan when zoomed in.
- **Before / After / Split** (top bar): show the unedited preview, the edited
  one, or both with a divider you can drag.
- **Hold `\`**: show the before (unedited) preview; release to show the after
  preview. With no edits yet, before and after look the same.

## Export

1. Click **Export** in the top bar (enabled after a successful open).
2. Enter a file name and choose JPEG, PNG, or TIFF.
3. For JPEG, set the quality from 10–100 (default 95).
4. Choose what information to keep in the file:
   - **Keep metadata** (on): camera settings and date.
   - **Keep location** (off): where the photo was taken. Leave it off for photos
     you share.
5. Click **Export** and pick the destination folder.
6. Saving runs in the background. On success, a short confirmation appears at the
   bottom of the window.

Your edits are applied to the full-resolution photo. The original is protected:
Chiaro refuses to export onto the photo you have open.

The Size option is shown but not available yet: the photo is not resized, though
cropping and straightening change its dimensions.

With **Keep location** off, Chiaro also removes the XMP, IPTC and camera maker
notes stored in the EXIF data, because they can name a place. The color profile is
always kept.

**Shortcut:** Ctrl+Shift+S (Cmd+Shift+S on macOS).

## Save edits

Your adjustments are saved only when you ask. **Save edits** (Ctrl+S / Cmd+S)
writes them next to the photo as `photo.jpg.photoai.json`, and the next time you
open that photo they are restored. The photo itself is never changed. If the
file cannot be read, the photo opens unedited and the file is left as it was.

**Shortcut:** Ctrl+S (Cmd+S on macOS).

## Busy state and errors

While a load or save is in progress, Open and Export are disabled so you cannot
start a second I/O job. If loading or saving fails, an **Image I/O Error** dialog
shows the message; the top bar buttons become available again (Export only if an
image is loaded).

## Keyboard shortcuts

| Action          | Shortcut (Linux / Windows) | Shortcut (macOS) |
| --------------- | -------------------------- | ---------------- |
| Open…           | Ctrl+O                     | Cmd+O            |
| Save edits      | Ctrl+S                     | Cmd+S            |
| Export…         | Ctrl+Shift+S               | Cmd+Shift+S      |
| Fit to Window   | Ctrl+0                     | Cmd+0            |
| Actual Size     | Ctrl+1                     | Cmd+1            |
| Pan             | Space + drag                | Space + drag     |
| Before / after  | Hold `\`                   | Hold `\`         |
