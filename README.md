# SnapTranslate

Offline OCR and translation desktop application for Windows, built entirely with Python.

## Project goals

- Offline-first: core OCR and translation features must work without network access.
- CPU-first: NVIDIA CUDA is not required.
- Chinese, English, and Japanese are the initial priority languages.
- Desktop UI built with PySide6.
- Portable and installer distributions for Windows.

## Current status

**Phase 1 — project foundation.** The repository currently contains the application skeleton and a minimal PySide6 desktop shell. OCR and translation engines are not integrated yet; their model choices will be made after local quality, speed, memory, and offline tests.

## Requirements

- Windows 10 or Windows 11
- Python 3.14 (64-bit)
- Git

## Development setup

PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
py -m pip install -e ".[dev]"
```

If PowerShell blocks virtual-environment activation, use the environment's Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Run

```powershell
py main.py
```

## Run tests

```powershell
py -m pytest -v
```

## Project layout

```text
src/snaptranslate/   Application package
tests/               Automated tests
docs/                Architecture and development notes
main.py              Development entry point
pyproject.toml       Project metadata and tool configuration
requirements.txt     Runtime dependencies
```

## Planned milestones

1. Project foundation and development environment
2. OCR engine evaluation and implementation
3. Offline translation model evaluation and implementation
4. Screen capture engine
5. Desktop workflow integration
6. History, settings, and persistence
7. Performance, compatibility, and offline testing
8. Windows portable and installer builds

See [docs/development.md](docs/development.md) for the development workflow.
