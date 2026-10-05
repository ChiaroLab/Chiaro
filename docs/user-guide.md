# User guide

How to install and use Photo AI Editor with the features available today.

## What you can do today

- Open a JPEG, PNG, or TIFF image
- Preview it scaled to fit the window
- Save As to JPEG, PNG, or TIFF (with a JPEG quality prompt)

Adjustment controls and the AI Analyze flow are not wired into the UI yet. You
can still open and re-save images without editing them.

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/) for install and run
- A desktop environment with a display (this is a Qt app)

## Install and launch

From the repository root:

```bash
uv sync
uv run photoai
```

The window title is **Photo AI Editor**. Until you open a file, the center area
shows “Open an image to begin”.

## Open an image

1. Choose **File → Open…** or use the Open toolbar button.
2. Pick a JPEG (`.jpg` / `.jpeg`), PNG (`.png`), or TIFF (`.tif` / `.tiff`).
3. The image loads in the background; Open and Save As stay disabled until loading
   finishes.

EXIF orientation is applied on load so the preview matches how the camera
intended the photo to be shown.

**Shortcut:** Ctrl+O (Cmd+O on macOS).

## Preview

The loaded image is scaled to fit the window while keeping aspect ratio. Resizing
the window updates the fit. There is no zoom or pan in the current UI.

## Save As

1. Choose **File → Save As…** or use the Save As toolbar button (enabled after a
   successful open).
2. Choose JPEG, PNG, or TIFF and a destination path.
3. For JPEG, enter a quality from 1–100 (default 95).
4. Saving runs in the background. On success, the status bar shows the saved path
   briefly.

EXIF and ICC profile data are preserved when the original image provided them.

**Shortcut:** Ctrl+Shift+S (Cmd+Shift+S on macOS).

## Busy state and errors

While a load or save is in progress, Open and Save As are disabled so you cannot
start a second I/O job. If loading or saving fails, an **Image I/O Error** dialog
shows the message; toolbar actions become available again (Save As only if an
image is loaded).

## Keyboard shortcuts

| Action   | Shortcut (Linux / Windows) | Shortcut (macOS) |
| -------- | -------------------------- | ---------------- |
| Open…    | Ctrl+O                     | Cmd+O            |
| Save As… | Ctrl+Shift+S               | Cmd+Shift+S      |
