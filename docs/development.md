# Development workflow

## Phase 1 scope

The first milestone establishes a reproducible Python 3.14 environment and a launchable PySide6 shell. It deliberately does not include OCR or translation model dependencies yet.

### Local setup

1. Install 64-bit Python 3.14.
2. Create and activate a virtual environment with `py -3.14 -m venv .venv`.
3. Install runtime and development dependencies.
4. Install the package in editable mode.
5. Launch with `py main.py`.
6. Run tests with `py -m pytest -v`.

### Engineering rules

- Keep UI code under `src/snaptranslate/ui/`.
- Keep OCR, screenshot, and translation engines as independent modules under `core/` when those milestones begin.
- Never run model inference on the Qt main thread; use worker threads and communicate through Qt signals.
- Store user data under the operating system's user data directory, not beside the executable.
- Do not commit downloaded model weights or user data.
- Core OCR and translation functionality must be testable with network access disabled.
- Evaluate every native or machine-learning dependency against Python 3.14 and Windows x64 before adoption.

## Model evaluation gate

Before selecting production models, record for each candidate:

- Supported language pairs and directionality
- License and redistribution terms
- Model download size and installed size
- CPU inference latency on the target PC
- Peak memory use
- Translation quality on a fixed Chinese/English/Japanese test set
- Whether runtime inference works fully offline
- Availability of compatible Windows x64 wheels for Python 3.14

Do not treat a model as selected until it passes the evaluation gate.
