# Firefox Translations / Bergamot integration

## Selected runtime direction

SnapTranslate uses Mozilla's prebuilt Bergamot WebAssembly runtime hosted
inside a local Qt WebEngine page. We will not require users or CI to compile
the Bergamot C++ project.

The runtime is bundled with the application; translation models are installed
as independent language-direction packages. Additional directions are
downloaded only after an explicit user action. Installed packages must work
fully offline.

See [bergamot-wasm-runtime.md](bergamot-wasm-runtime.md) for compatibility,
implementation, and acceptance requirements.

## Distribution sources are separate

Mozilla distributes the WebAssembly runtime through Firefox Remote Settings
(the `translations-wasm-v2` collection used by the pinned runtime record).

Language models are a separate distribution path. The public
`mozilla/translations` project documents the model registry and public Google
Cloud Storage bucket. Its live `models.json` registry contains a `baseUrl`
and per-direction model entries. Each entry contains a model, lexical
shortlist, and either one shared vocabulary or separate source/target
vocabularies. Artifact keys in the registry include `lexicalShortlist`,
`srcVocab`, and `trgVocab`; SnapTranslate normalizes these to Bergamot's
runtime keys `lex`, `srcvocab`, and `trgvocab`.

Do not migrate language-model downloads to Remote Settings merely because the
WASM runtime uses Remote Settings. Keep the two distribution mechanisms
independent and verify each artifact using its own metadata.

## Existing native adapter

`src/snaptranslate/core/translation/bergamot_engine.py` is an experimental
native-extension adapter with mocked unit tests. It is not the selected release
runtime, is not wired into the desktop UI, and must not be treated as a working
translation engine until a real native build and real-model test pass.

## Product constraints

- Default language directions: Chinese → English and English → Chinese.
- Additional directions are opt-in downloads.
- No English pivot is performed by SnapTranslate.
- CPU execution is required; NVIDIA CUDA is not a product prerequisite.
- No online translation API or hidden network access is permitted.
- Preserve Mozilla Public License 2.0 notices for the runtime and model data.

## Current implementation status

- Live Mozilla GCS registry schema is confirmed; parser normalizes the registry
  artifact keys to the names expected by the Bergamot Worker.
- The model store decompresses gzip artifacts, checks published uncompressed
  size and SHA-256 values when supplied, and installs a manifest atomically.
- The model store still needs a real download-and-load test using the pinned
  WASM runtime. Unit tests alone do not prove model compatibility.
- The Python/Qt WebEngine host and UI integration are still pending.
