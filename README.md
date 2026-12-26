<p align="center">
  <img src="imgs/logo.png" alt="Chiaro logo" width="200">
</p>

# Chiaro

Chiaro is a desktop photo editor built in Python. It runs entirely on your computer:
it has no cloud services, accounts or telemetry, and your photos never leave your
machine.

**Status:** early MVP. You can open JPEG/PNG/TIFF files, adjust them with sliders,
compare before and after, save your edits next to the photo, and export. Photo
analysis is not available yet.

**Planned:** a lightweight neural network, also running locally, that spots common
problems: underexposure, color casts, low contrast, noise, blur and tilted horizons.
Chiaro will then propose non-destructive fixes, each explained in plain language, with
its own on/off switch and strength slider. The AI suggests; you stay in control.

## Requirements

- Python 3.15+
- [uv](https://docs.astral.sh/uv/)

## Quick start

```bash
uv sync
uv run photoai
```

## Documentation

- [Tutorial](docs/tutorials/edit-your-first-photo.md) — edit your first photo, step by step
- [User guide](docs/user-guide.md) — how-to guides, controls and shortcuts
- [Development guide](docs/development.md) — setup, architecture, and contributing
