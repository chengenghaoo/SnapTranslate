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
- Translation runs on M2M100 through the CTranslate2 CPU INT8 runtime. Install it with `py -m pip install -e ".[translation-ctranslate2]"`.
- Two models are offered: `m2m100-418m-int8` (default, shipped with the installer) and `m2m100-1-2b-int8` (optional, downloaded on demand). Both are described in `models/translation_catalog.json`.
- Every language pair is translated directly. There is no English pivot, and a missing direction is reported as an error rather than silently routed through another language.
- The UI exposes the global screenshot shortcut in Settings. Default: Ctrl+Shift+S.
- OCR defaults to PP-OCRv5 mobile detection and recognition models to reduce CPU inference time. The installer pre-seeds the PaddleX model cache, so the first OCR run needs no network.
- Do not claim OCR or translation performance acceptance until measured on the user's actual screenshots and hardware. Record first-load time separately from warm inference time.

### Native runtime ordering

CTranslate2 and PaddlePaddle each ship their own `libiomp5md.dll`. Windows keeps the first
copy loaded for the whole process, so the load order decides which runtime both libraries
use. Loading PaddlePaddle first leaves CTranslate2 unable to resolve its newer OpenMP
symbols. Startup therefore imports CTranslate2 before PaddlePaddle, including when no
translation model is installed.

CTranslate2 also builds an Intel OpenMP thread pool bound to the thread that loads it.
If that thread exits, the pool is torn down while the Qt main thread is still running and
the process aborts with `0xC0000409`. The translation preload thread is therefore kept
alive for the whole session and is only stopped in `closeEvent`. Do not reconnect
`thread.quit` or `thread.deleteLater` in `_start_translation_preload`, and do not replace
the `_translation_preloading` flag with an `isRunning()` check — the thread now always runs.
