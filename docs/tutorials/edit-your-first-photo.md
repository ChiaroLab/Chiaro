# Edit your first photo with Chiaro

In this tutorial we will rescue a photo that is far too dark. We will brighten it,
adjust its contrast and color, crop it, save our edits, and export a finished JPEG.
It takes about 15 minutes.

This is where we are heading, with the original on the left and our version on the
right:

![Chiaro showing the dark original on the left and the edited photo on the right](../images/split-view.png)

## Before you begin

You need a Windows computer with [Git](https://git-scm.com/) and
[uv](https://docs.astral.sh/uv/) installed.

## Step 1: Install and start Chiaro

Open PowerShell and run:

```powershell
git clone https://github.com/TommasoFerrario18/AI-Photo-Editor.git
cd AI-Photo-Editor
uv sync
```

The last command downloads what Chiaro needs, so the first run can take a few
minutes.

Next, copy the practice photo into a new folder, `chiaro-tutorial`, in your home
folder:

```powershell
New-Item -ItemType Directory -Force "$HOME\chiaro-tutorial"
Copy-Item tests\fixtures\images\02_underexposed.jpg "$HOME\chiaro-tutorial\my-photo.jpg"
```

Now start the app:

```powershell
uv run photoai
```

You should see a window titled **Chiaro** with the message "Drop a photo here or
click Open". The sliders on the right are gray because no photo is open yet.

## Step 2: Open the photo

1. Click **Open** in the top bar.
2. Go to your home folder, then `chiaro-tutorial`, and open `my-photo.jpg`.

You should see a very dark portrait of a person next to lilac flowers. The bottom
left corner shows `my-photo.jpg` and `4007 × 6010 px`.

![The dark practice photo open in Chiaro](../images/photo-open.png)

Notice the small chart at the top of the **Adjust** panel. This is the histogram.
All its bars are bunched up on the left, the dark side.

## Step 3: Brighten it

In the **Light** group, drag the **Brightness** slider to the right until its value
reads `+1.5 EV`. Being off by 0.1 is fine.

The face and flowers should now be clearly visible. Look at the histogram again: the
bars have spread to the right.

If you go too far, double-click the slider. It jumps back to `0.0 EV` and you can try
again.

## Step 4: Adjust contrast and color

1. Drag **Contrast** to about `+10`. The bright and dark parts separate a little more.
2. In the **Color** group, drag **Warmth** to about `-10`. The skin becomes slightly
   less orange.

These changes are subtle. Your window should now look like this:

![The brightened photo with Brightness at +1.5 EV, Contrast at +10 and Warmth at -10](../images/adjusted.png)

## Step 5: Compare with the original

1. Click **Split** in the top bar. The original appears on the left and your version
   on the right.
2. Drag the round white handle left and right across the photo.
3. Click **After** to return to your version.

You have already turned an almost black photo into a usable portrait.

## Step 6: Crop it

1. Scroll to the bottom of the **Adjust** panel, to the **Geometry** group.
2. Under **Crop**, click **4:5**.

The photo becomes less tall: Chiaro has trimmed the top and bottom equally.

Click the **Undo** arrow in the top bar. The full photo comes back. Click the **Redo**
arrow next to it, and the crop returns.

## Step 7: Save your edits

Press **Ctrl+S**. The message "Saved edits" appears briefly at the bottom of the
window.

Let's check that it worked:

1. Close Chiaro.
2. Start it again with `uv run photoai`.
3. Open `my-photo.jpg` again.

The photo opens with all your edits in place, and the sliders are where you left them.

Look in the `chiaro-tutorial` folder. Next to your photo there is a new file,
`my-photo.jpg.photoai.json`, which holds your edits. The photo itself has not changed.

## Step 8: Export the finished photo

1. Click **Export** in the top bar. The suggested name is `my-photo-edited`, and
   **JPEG** is already selected.

   ![The export dialog with JPEG selected and quality at 95%](../images/export-dialog.png)

2. Click **Export**.
3. In the window that opens, keep the `chiaro-tutorial` folder and click **Save**.

After a few seconds you should see "Exported my-photo-edited.jpg" at the bottom of the
window.

Open `my-photo-edited.jpg` from the `chiaro-tutorial` folder. It is bright and cropped,
ready to share. Open `my-photo.jpg` too: it is still the dark original.

## What you've done

You took a photo from almost black to finished: you brightened it, adjusted its
contrast and color, cropped it, saved your edits and exported a copy, all without
touching the original.

Now try it on one of your own photos. These guides will help:

- [How to fix a dark photo](../how-to/fix-a-dark-photo.md)
- [How to correct a color cast](../how-to/correct-a-color-cast.md)
- [How to straighten and crop a photo](../how-to/straighten-and-crop.md)
- [How to export a photo for sharing](../how-to/export-a-photo-for-sharing.md)

For every slider and shortcut, see
[Controls and shortcuts](../reference/controls-and-shortcuts.md).
