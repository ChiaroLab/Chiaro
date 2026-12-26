# How to save edits and continue later

This guide shows you how to keep your edits so that you can close Chiaro and pick up
where you left off.

Chiaro does not save automatically. If you close the window or open another photo with
unsaved edits, it asks whether to save them. **Don't save** discards them, and **Cancel**
lets you keep editing.

## Save your edits

Press **Ctrl+S**. The message "Saved edits" confirms it. There is no button for this.

Chiaro writes a small file next to the photo and leaves the photo itself unchanged. For
`beach.jpg`, the file is `beach.jpg.photoai.json`.

If a **Save edits** error appears, Chiaro probably cannot write to that folder. Copy the
photo to a folder you can write to, open the copy and make your edits there.

## Continue later

Open the same photo. Chiaro restores your edits automatically.

## Move or rename an edited photo

Keep the two files together and their names matching. If you rename `beach.jpg` to
`sunset.jpg`, rename `beach.jpg.photoai.json` to `sunset.jpg.photoai.json`.

## Start over

1. Close Chiaro, or open another photo.
2. Delete the photo's `.photoai.json` file.
3. Open the photo again. It appears without edits.

## If your edits don't come back

- **The photo opens unedited, with no message:** Chiaro found no saved edits. Check that
  the `.photoai.json` file is in the same folder and that its name matches the photo's.
- **"Saved edits could not be read; starting fresh" appears:** the file is damaged.
  Restore it from a backup if you have one. Until then, don't press **Ctrl+S**, because
  that replaces the file.

## Related

- [How to export a photo for sharing](export-a-photo-for-sharing.md): saved edits are
  visible only in Chiaro, so export the photo to use it elsewhere
- [Saved-edits file](../reference/controls-and-shortcuts.md#saved-edits-file)
