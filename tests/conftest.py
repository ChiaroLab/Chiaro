"""Shared pytest setup."""

import os

# Pixel-probing UI tests index grabbed images in logical pixels. On a scaled
# display `grab()` returns device pixels, so those probes would miss. Qt reads
# this when QApplication is created, so it must be set before the first qtbot use.
os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "0"
