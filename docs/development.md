# Development workflow

## Phase 1 — project foundation

The Python 3.13 environment and PySide6 desktop shell have been verified locally by the user. Keep the base install lightweight; OCR dependencies are an optional extra.

## Phase 2 — OCR engine

- OCR implementation: PaddleOCR 3.5.
- Runtime backend: PaddlePaddle 3.2.0 using the `paddle` inference engine.
- Device: CPU, to support Windows x64 systems without NVIDIA CUDA.
- CPU threads: 6 by default; tune after measuring latency and memory on target computers.
- Python target: 3.13.
- Install OCR dependencies with `py -m pip install -e ".[ocr]"`.
- The first inference downloads pretrained model files. Once cached locally, inference can run offline.
- Validate Chinese, English, and Japanese screenshots separately before declaring multilingual support complete.

### OCR result contract

The service returns a list of `OCRTextRegion` objects. Each object contains:

- `text`: recognized text line
- `polygon`: four or more image-coordinate points where available
- `confidence`: recognition confidence normalized to 0–1

The service is lazy-loaded so importing the desktop application does not initialize the OCR runtime or download models.

## Phase 3 — screenshot capture and OCR workflow

- Select a region from the virtual desktop with a transparent Qt overlay; Escape cancels.
- Capture the selected rectangle locally with MSS and Pillow.
- Run PaddleOCR in a dedicated QThread; never block the UI thread with inference.
- Windows global shortcut uses the native RegisterHotKey API; default is Ctrl+Shift+S.
- Shortcut preference is persisted through QSettings and unregistered on application exit.
- The first version supports one rectangular selection on the virtual desktop. Mixed-DPI multi-monitor validation remains a manual acceptance item.

## Engineering rules

- Keep UI code under `src/snaptranslate/ui/`.
- Keep OCR, screenshot, and translation engines as independent modules under `src/snaptranslate/core/`.
- Never run model inference on the Qt main thread; use worker threads and communicate through Qt signals.
- Store user data under the operating system's user data directory, not beside the executable.
- Do not commit downloaded model weights or user data.
- Core OCR and translation functionality must be testable with network access disabled.
- Evaluate every native or machine-learning dependency against Python 3.13 and Windows x64 before adoption.

## OCR model validation gate

Record for each language test:

- Image source and dimensions
- Expected text and actual recognized text
- Character error rate (CER)
- Inference latency on CPU
- Peak memory use
- Model cache size
- Whether inference succeeds with network access disabled after model download


## Phase 4 — offline translation and desktop workflow

- The screenshot workspace presents OCR source text and translated output side by side.
- The text translation page uses the same local translation engine.
- Argos Translate is an optional dependency; install with `py -m pip install -e ".[translation]"`.
- Install the four direction packages (zh↔en and ja↔en) once using `py scripts/install_translation_models.py`. This setup step needs internet; inference is local afterwards.
- Chinese↔Japanese uses English as a pivot when no direct package is installed.
- The UI exposes the global screenshot shortcut in Settings. Default: Ctrl+Shift+S.
- OCR defaults to PP-OCRv5 mobile detection and recognition models to reduce CPU inference time. The first use downloads these model files; later use is offline.
- Do not claim OCR or translation performance acceptance until measured on the user's actual screenshots and hardware. Record first-load time separately from warm inference time.
