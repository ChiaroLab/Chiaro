# Controls and shortcuts

Every control, keyboard shortcut and file type in Chiaro.

## Top bar

| Control | Function |
| --- | --- |
| **Open** | Opens a photo |
| **Undo**, **Redo** arrows | Step through the changes made since the photo was opened |
| **Before** | Shows the original |
| **After** | Shows the edited photo (default) |
| **Split** | Shows the original on the left and the edited photo on the right, with a movable divider |
| **−**, **+** | Zoom to the previous or next step: 25%, 50%, 100%, 200%, 400%. **−** stops at the fitted size |
| **Fit** | Fits the photo to the window |
| **100%** | Shows one photo pixel per screen pixel |
| **Export** | Opens the export dialog |

Zoom percentages refer to the photo's own pixels, also on displays with scaling. While you
edit, the canvas shows a preview whose long edge is at most 1600 pixels by default. When you
zoom in further than the preview's detail, the full-size photo replaces it shortly after
the last change. Exports always use the full resolution.

The mouse wheel zooms toward the pointer, between about 5% and 3200%.

## AI checklist

**Analyze photo** checks the original photo, without your edits, for these problems:

| Problem | Suggested fix |
| --- | --- |
| **Too dark** | **Brightness** |
| **Too bright** | **Brightness** or **Highlights**, limited so that pure white areas do not turn gray |
| **Low contrast** | **Contrast** |
| **Color tint** | **Warmth**, **Tint** or both |
| **Noise** | None yet |
| **Blurry** | **Sharpen** and **Radius** |
| **Tilted** | **Straighten** |

| Control | Function |
| --- | --- |
| Numbered circle | Switches a fix on or off. Fixes start switched off. Switching one off restores the values it replaced |
| **Strength** | Scales the fix from 0% to 150% of the suggestion, up to the slider's limit. Sliders you moved under **Fine-tune** keep their value, except the one that sets the strength (the first the fix changes) |
| **Fine-tune** | Shows the individual sliders of the fix |
| **Apply all** | Switches on every fix except **Color tint**, as one undo step. A blue sky or a sunset can look like a tint, so you decide on that one |
| **Reset to AI suggestion** | Returns the fixes that are on to their suggested values |
| **Cancel** | Stops waiting for the analysis |

Fixes move the sliders in the Adjust panel, and moving those sliders changes the fix.

The **Straighten** fix keeps quarter turns: a photo turned by 90° stays turned. It replaces
smaller angles.

## Adjust panel

Double-clicking a slider resets it to its default. **Reset** next to a group name resets
every slider in the group, but not the crop. The arrow at the top collapses the panel.

| Group | Slider | Range | Default | Effect |
| --- | --- | --- | --- | --- |
| Light | **Brightness** | −3.0 to +3.0 EV | 0.0 EV | Darkens or brightens the whole photo |
| Light | **Contrast** | −100 to +100 | 0 | Decreases or increases the difference between dark and bright areas |
| Light | **Highlights** | −100 to +100 | 0 | Darkens or brightens bright areas |
| Light | **Shadows** | −100 to +100 | 0 | Darkens or brightens dark areas |
| Color | **Warmth** | −100 to +100 | 0 | Shifts colors toward blue or orange |
| Color | **Tint** | −100 to +100 | 0 | Shifts colors toward green or magenta |
| Color | **Saturation** | −100 to +100 | 0 | Weakens or strengthens all colors equally; −100 is black and white |
| Color | **Vibrance** | −100 to +100 | 0 | Weakens or strengthens colors, mostly muted ones |
| Detail | **Sharpen** | 0 to 200 | 0 | Strength of sharpening |
| Detail | **Radius** | 0.5 to 10.0 | 1.0 | Width of the sharpened edges, in full-resolution pixels; no effect when **Sharpen** is 0 |
| Geometry | **Straighten** | −180.0° to +180.0° | 0.0° | Rotates clockwise (negative) or counterclockwise (positive); trims the empty corners |

### Crop presets

| Preset | Width to height |
| --- | --- |
| **Original** (default) | Full photo |
| **1:1** | Square |
| **4:5** | Portrait |
| **16:9** | Widescreen |

Crops are centered. The crop is calculated from the straightened photo, and recalculated
when **Straighten** changes. The ratio is exact to the nearest pixel.

### Histogram

| Mode | Shows |
| --- | --- |
| **RGB** (default) | Red, green and blue levels |
| **Luma** | Overall brightness |
| **Both** | All of the above |

Dark tones are on the left and bright tones on the right. The histogram describes the
edited photo.

## Keyboard shortcuts

| Action | Windows and Linux | macOS |
| --- | --- | --- |
| Open | Ctrl+O | Cmd+O |
| Save edits | Ctrl+S | Cmd+S |
| Export | Ctrl+Shift+S | Cmd+Shift+S |
| Undo | Ctrl+Z | Cmd+Z |
| Redo | Ctrl+Shift+Z or Ctrl+Y (Windows) | Cmd+Shift+Z |
| Fit to window | Ctrl+0 | Cmd+0 |
| 100% zoom | Ctrl+1 | Cmd+1 |
| Show the original while held | `\` | `\` |
| Move around a zoomed photo | Space + drag | Space + drag |

`\` and Space work only when the photo has keyboard focus. Clicking the photo gives it
focus.

## File formats

| Format | Extensions |
| --- | --- |
| JPEG | `.jpg`, `.jpeg` |
| PNG | `.png` |
| TIFF | `.tif`, `.tiff` |

These formats can be opened and exported. RAW files are not supported.

16-bit grayscale files can be opened; 32-bit grayscale files are refused. Exports are
always 8-bit. Photos above 160 megapixels are refused.

Transparent areas become white, 16-bit color is reduced to 8-bit, and only the first page
of a TIFF is opened. Chiaro shows a message when it opens such a photo; the original file
is not changed.

Photos with another color profile, such as Display P3 or Adobe RGB, are converted to sRGB
when opened. Colors outside sRGB are replaced by the closest sRGB color. A profile that
cannot be used is ignored.

## Export options

| Option | Values | Default |
| --- | --- | --- |
| **File name** | Any name without `/ \ : * ? " < > \|` | Original name plus `-edited` |
| **Format** | JPEG, PNG, TIFF | JPEG |
| **Quality** | 10% to 100%, JPEG only | 95% |
| **Size** | Not available yet; exports are not resized | Original |
| **Keep metadata** | On or off | On |
| **Keep location** | On or off; requires **Keep metadata** | Off |

- With **Keep location** off, exports contain no GPS, XMP, IPTC or camera maker-note data.
- With **Keep metadata** off, exports contain no EXIF data.
- Exports always use the sRGB color space and include an sRGB color profile.
- Exporting onto the open photo is refused.

## Saved-edits file

| Property | Value |
| --- | --- |
| Name | Photo file name plus `.photoai.json`, for example `beach.jpg.photoai.json` |
| Location | Same folder as the photo |
| Written | By **Save edits**, or by **Save** when Chiaro asks about unsaved edits |
| Read | When the photo is opened |
| Contents | Slider values and crop, as JSON; no image data |

A file that cannot be read is ignored and left unchanged, and the photo opens without
edits. Adjustments missing from the file start at their default values.
