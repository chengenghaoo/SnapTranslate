# SnapTranslate

Offline OCR and translation desktop application for Windows, built entirely with Python.

## Project goals

- Offline-first: core OCR and translation features must work without network access.
- CPU-first: NVIDIA CUDA is not required.
- Chinese, English, and Japanese are the initial priority languages.
- Desktop UI built with PySide6.
- Portable and installer distributions for Windows.

## Current status

**Phase 2 — OCR engine integration in progress.** PaddleOCR 3.5 is integrated behind a lazy-loaded service using the PaddlePaddle CPU backend. The first model run requires a network connection to download model files; subsequent runs can work offline after the models are cached. OCR has not yet been validated against the project's Chinese, English, and Japanese test-image set.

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

Install the OCR engine as an additional extra:

```powershell
py -m pip install -e ".[ocr]"
```

The OCR extra uses PaddleOCR 3.5 with PaddlePaddle 3.2.0 on CPU. Python 3.13 is the project's current development target. See the official [PaddleOCR installation guide](https://www.paddleocr.ai/v3.5.0/en/version3.x/paddlepaddle_installation.html).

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
