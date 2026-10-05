# AI Photo Editor

Desktop photo editor (Python / PySide6). The long-term goal is an AI advisor that
diagnoses a photo and proposes an editable recipe of non-destructive fixes. Today
the app is an early MVP focused on image open, preview, and save.

**Status:** you can open JPEG/PNG/TIFF files, preview them fit-to-window, and Save
As. Adjustment sliders and the Analyze flow are not in the UI yet.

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
