<p align="center">
  <img src="imgs/logo.png" alt="Chiaro logo" width="200">
</p>

# Chiaro

Chiaro is a desktop photo editor built in Python. It runs entirely on your computer:
it has no cloud services, accounts or telemetry, and your photos never leave your
machine.

**Status:** early MVP. You can open JPEG/PNG/TIFF files, adjust them with sliders,
compare before and after, save your edits next to the photo, and export. Chiaro can also
analyze a photo for common problems: wrong exposure, color casts, low contrast, noise,
blur and tilted horizons. It suggests non-destructive fixes for all of them except noise,
each explained in plain language, with its own on/off switch and strength slider.

**Planned:** a lightweight neural network, also running locally, that spots problems the
current measurements miss. The AI suggests; you stay in control.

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

## License

Copyright (C) 2026 Tommaso Ferrario

Chiaro is free software, licensed under the [GNU General Public License](LICENSE),
version 3 or (at your option) any later version. It comes with no warranty.

The bundled Figtree fonts are licensed separately under the
[SIL Open Font License 1.1](src/photoai/ui/assets/fonts/OFL.txt).

The sample photos in [tests/fixtures/images](tests/fixtures/images/README.md), also shown in
the documentation screenshots, come from Pexels and are used under the
[Pexels License](https://www.pexels.com/license/), not the GPL.
