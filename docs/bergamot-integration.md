# Firefox Translations / Bergamot integration

## Selected runtime direction

SnapTranslate will use Mozilla's prebuilt Bergamot WebAssembly runtime hosted
inside a local Qt WebEngine page. We will not require users or CI to compile the
Bergamot C++ project.

The runtime is bundled with the application; translation models are installed
as independent language-direction packages. Additional model directions are
downloaded only after an explicit user action. Installed packages must work
fully offline.

See [bergamot-wasm-runtime.md](bergamot-wasm-runtime.md) for compatibility,
implementation, and acceptance requirements.

## Existing native adapter

`src/snaptranslate/core/translation/bergamot_engine.py` is an experimental
native-extension adapter with mocked unit tests. It is not the selected release
runtime, is not wired into the desktop UI, and must not be treated as a working
translation engine until a real native build and real-model test pass.

## Model-store migration required

The existing `bergamot_model_store.py` reads Mozilla's legacy Google Cloud
`models.json` catalog and decompresses gzip artifacts. Current Firefox source
uses Remote Settings v2 collections, Bergamot WASM major version 4, language
model major version 3, and zstd-compressed records. The catalog and downloader
must be migrated and tested against current official records before shipping.

## Product constraints

- Default language directions: Chinese → English and English → Chinese.
- Additional directions are opt-in downloads.
- No English pivot is performed by SnapTranslate.
- CPU execution is required; NVIDIA CUDA is not a product prerequisite.
- No online translation API or hidden network access is permitted.
- Preserve Mozilla Public License 2.0 notices for the runtime and model data.
