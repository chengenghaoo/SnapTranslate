# Development workflow

## Phase 1 — project foundation

The Python 3.14 environment and PySide6 desktop shell have been verified locally by the user. Keep the base install lightweight; OCR dependencies are an optional extra.

## Phase 2 — OCR engine

- OCR implementation: PaddleOCR 3.5.
- Runtime backend: ONNX Runtime, explicitly selected with `engine="onnxruntime"`.
- Device: CPU, to support Windows x64 systems without NVIDIA CUDA.
- Do not install PaddlePaddle in the Python 3.14 Windows environment; its currently published Windows wheels do not cover this interpreter.
- Install OCR dependencies with `py -m pip install -e ".[ocr]"`.
- The first inference downloads pretrained model files. Once cached locally, inference can run offline.
- Validate Chinese, English, and Japanese screenshots separately before declaring multilingual support complete.

### OCR result contract

The service returns a list of `OCRTextRegion` objects. Each object contains:

- `text`: recognized text line
- `polygon`: four or more image-coordinate points where available
- `confidence`: recognition confidence normalized to 0–1

The service is lazy-loaded so importing the desktop application does not initialize the OCR runtime or download models.

## Engineering rules

- Keep UI code under `src/snaptranslate/ui/`.
- Keep OCR, screenshot, and translation engines as independent modules under `src/snaptranslate/core/`.
- Never run model inference on the Qt main thread; use worker threads and communicate through Qt signals.
- Store user data under the operating system's user data directory, not beside the executable.
- Do not commit downloaded model weights or user data.
- Core OCR and translation functionality must be testable with network access disabled.
- Evaluate every native or machine-learning dependency against Python 3.14 and Windows x64 before adoption.

## OCR model validation gate

Record for each language test:

- Image source and dimensions
- Expected text and actual recognized text
- Character error rate (CER)
- Inference latency on CPU
- Peak memory use
- Model cache size
- Whether inference succeeds with network access disabled after model download
