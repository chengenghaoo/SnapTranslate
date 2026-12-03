# SnapTranslate

Offline OCR and translation desktop application for Windows, built entirely with Python.

## Project goals

- Offline-first: core OCR and translation features must work without network access.
- Default translation experience: automatically translate Chinese ↔ English; additional language directions are opt-in downloads.
- CPU-first: NVIDIA CUDA is not required.
- Chinese, English, and Japanese are the initial priority languages.
- Desktop UI built with PySide6.
- Portable and installer distributions for Windows.

## Current status

**Phase 4 — screenshot OCR and offline translation workflow in progress.** The desktop app now has a redesigned two-column screenshot translation workspace, a text translation page, and configurable global screenshot shortcut (default `Ctrl+Shift+S`). OCR uses the lighter PP-OCRv5 mobile detection/recognition models on CPU. Argos Translate is integrated as an optional local translation backend; install the language packages once, then translation runs offline. Real-machine performance and translation quality still require user acceptance testing.


## Translation engine migration: Firefox Translations (Bergamot)

The standard translation model provider is migrating from Argos to Mozilla
Firefox Translations (Bergamot). The first implementation stage now includes a
live Mozilla model-registry parser and an on-demand local model store. It
selects stable release models, keeps each direction separate, downloads model
artifacts only after an explicit action, decompresses them, verifies the model
SHA-256, and records a local license/source manifest.

The official registry currently provides these direct directions for our
priority languages: Chinese → English, English → Chinese, Japanese → English,
and English → Japanese. The official registry does not currently list direct
Chinese ↔ Japanese models. SnapTranslate will not silently translate those
directions through English.

The model catalog/store is in
src/snaptranslate/core/translation/bergamot_model_store.py. Runtime inference
and the Settings-page connection are the next implementation stages. Until
those stages pass Windows acceptance tests, the current desktop UI still uses
the legacy Argos adapter.

See docs/bergamot-integration.md for the architecture, model sizes, licensing,
and implementation status.

## Requirements

- Windows 10 or Windows 11
- Python 3.13 (64-bit)
- Git

## Development setup

PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
py -m pip install -e ".[dev]"
```

Install the OCR engine and the offline translation engine as optional extras:

```powershell
py -m pip install -e ".[ocr,translation]"
```

The translation workspace defaults to **automatic Chinese ↔ English translation**: Chinese input is translated to English, and English input is translated to Chinese. Other target languages can be selected explicitly after their model direction is installed.

The Settings page includes an in-app model manager. Refresh the catalog while online, select a direction, and download it; the download runs in a background thread so the interface remains responsive. Models remain installed locally and can be used offline.

For developer testing, you can still install only the translation direction you need from PowerShell. The installer skips packages already installed:

```powershell
# Interactive selection
py scripts/install_translation_models.py

# Install exactly one direction
py scripts/install_translation_models.py --from zh --to en

# Inspect installation status
py scripts/install_translation_models.py --list
```

Each direction is an independent optional package; installing Chinese → English does not install English → Chinese. The installer does not download all directions automatically. Direct Chinese ↔ Japanese availability depends on the Argos catalog; an English-pivot route must not be assumed to have equivalent quality.

**Packaging note:** the in-app model manager is implemented, but the default Chinese ↔ English model weights are not yet bundled in a Windows release installer. Until the release packaging step is completed, a fresh development environment must install both directions once. Do not treat the current source checkout as a ready-to-ship offline installer.

Argos is the current implementation baseline, not the final model decision. See [docs/translation-model-selection.md](docs/translation-model-selection.md) for licensing, size, quality, and CPU evaluation criteria. After installing a direction, run `py scripts/translation_benchmark.py` to generate a local translation review report.

The OCR extra uses PaddleOCR 3.5 with PaddlePaddle 3.2.0 on CPU. The default PP-OCRv5 mobile models trade some accuracy for lower CPU latency compared with server models. Python 3.13 is the project's current development target. See the official [PaddleOCR installation guide](https://www.paddleocr.ai/v3.5.0/en/version3.x/paddlepaddle_installation.html).

If PowerShell blocks virtual-environment activation, use the environment's Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pip install -e ".[ocr]"
```

## Run

```powershell
py main.py
```

## Run tests

```powershell
py -m pytest -v
```

## Multilingual OCR validation

After installing the OCR extra, run the reproducible Chinese, English, and Japanese validation:

```powershell
py scripts/ocr_validation.py
```

The script generates its own clean text images using installed Windows fonts, runs PaddleOCR, calculates character error rate (CER), and writes a JSON report to `artifacts/ocr_validation/report.json`. It ignores whitespace for Chinese/Japanese and normalizes English whitespace and letter case. The 5% CER threshold is a project target for these clean synthetic samples, not a general OCR accuracy guarantee. The first call loads/warm-ups the models; model files must already be cached for a fully offline run.


## Real-world screenshot OCR validation

The synthetic multilingual test checks clean text rendering only. Generate three screenshot-style samples (a webpage, a desktop settings dialog, and a game subtitle scene), together with their exact ground-truth text:

```powershell
py scripts/generate_ocr_realworld_samples.py
```

The PNGs and `manifest.json` are written to `artifacts/ocr_realworld/samples/`. Each visible text label is drawn through one helper that also records the exact same string; the manifest `expected` text is assembled from those recorded draw calls, so the image content and ground truth cannot drift through separately maintained text copies. The webpage button uses English-only text to avoid platform-dependent missing-glyph boxes. These are deterministic locally generated interface-like samples, not captures from third-party applications. Then run OCR and calculate CER:

```powershell
py scripts/ocr_realworld_validation.py
```

The report is written to `artifacts/ocr_realworld/report.json`. It includes CER, detected region count, mean confidence, and inference time for each image. The script processes files locally and does not upload them. The three samples exercise mixed Chinese/English webpage text, small English UI labels, and Japanese subtitles over a game-like background. CER does not measure reading order or layout quality, so inspect the recognized output as well.

For an offline-cache check, first run OCR once while connected so the model files are cached. Then disconnect the network completely and run the same validation command again. A successful run without network access confirms that the current model cache is sufficient on that machine. Do not delete the PaddleX model cache during this check.

## OCR service smoke test

After installing the OCR extra, run this command with a local image:

```powershell
py scripts/ocr_smoke_test.py "C:\path\to\sample.png"
```

The first run downloads the pretrained model. Later runs can work offline while the model remains cached. The service returns text, polygon coordinates, and confidence scores. Model weights are cached locally by PaddleX and are not committed to this repository.

## Project layout

```text
src/snaptranslate/   Application package
  core/ocr/          OCR service and result models
tests/               Automated tests
docs/                Architecture and development notes
main.py              Development entry point
pyproject.toml       Project metadata and tool configuration
requirements.txt     Base runtime dependencies
```

## Planned milestones

1. Project foundation and development environment
2. OCR engine integration and Chinese/English/Japanese validation
3. Offline translation model evaluation and implementation
4. Screen capture engine
5. Desktop workflow integration
6. History, settings, and persistence
7. Performance, compatibility, and offline testing
8. Windows portable and installer builds

See [docs/development.md](docs/development.md) for the development workflow.
