<p align="center">
  <img src="imgs/logo.png" alt="Chiaro logo" width="200">
</p>

# Chiaro

Chiaro is a desktop photo editor built in Python. Open a photo and Chiaro analyzes
it with a lightweight neural network trained to spot common problems: underexposure,
color casts, low contrast, noise, blur and tilted horizons. It then proposes a set
of non-destructive fixes, each explained in plain language, with its own on/off
switch and strength slider. The AI suggests; you stay in control. Everything runs
locally, so your photos never leave your computer.

**Status:** early MVP. You can open JPEG/PNG/TIFF files, preview them fit-to-window,
adjust them with sliders, and export. The AI Analyze flow is not in the UI yet.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)

## Quick start

```bash
uv sync
uv run photoai
```

## Documentation

- [User guide](docs/user-guide.md) — install and use the current app
- [Development guide](docs/development.md) — setup, architecture, and contributing
