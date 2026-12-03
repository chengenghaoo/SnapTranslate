# Bergamot WebAssembly runtime plan

## Decision

Use Mozilla's prebuilt Bergamot WebAssembly runtime rather than compiling a
Python/C++ extension in SnapTranslate CI.

The runtime will be embedded locally in the PySide6 application. Translation
models remain separate, independently downloadable language-direction packages.
The runtime and models must be pinned to compatible Mozilla releases.

This preserves the product design:

- The installer contains the application and its translation runtime.
- The initial model pack contains only the selected default directions.
- Additional directions are downloaded only after the user requests them.
- Installed model packages remain usable without network access.
- Each direction is independent. No English pivot is performed by SnapTranslate.

## Why WebAssembly

Mozilla documents Bergamot as a WebAssembly translation engine and ships the
engine to Firefox through Remote Settings. This avoids compiling the full native
C++ project and its vcpkg dependencies for every application build.

Official references:

- Firefox Bergamot engine overview:
  https://firefox-source-docs.mozilla.org/toolkit/components/translations/resources/03_bergamot.html
- Firefox translation model/runtime versioning:
  https://firefox-source-docs.mozilla.org/toolkit/components/translations/resources/02_contributing.html
- Upstream WASM JavaScript API:
  https://github.com/browsermt/bergamot-translator/tree/main/wasm
- Mozilla Firefox implementation:
  https://github.com/mozilla-firefox/firefox/tree/main/toolkit/components/translations

## Compatibility requirements

The pinned Firefox runtime record uses Remote Settings v2 and a zstd-compressed
WASM attachment. The language-model catalog is a separate distribution path:
Mozilla's published Firefox Translations model documentation identifies a
Google Cloud Storage model registry and compressed model artifacts. Do not
assume that the runtime's Remote Settings/zstd transport also applies to the
language models. The existing model-store parser must be checked against the
live official catalog and each artifact's metadata before being treated as
production-ready.

Before implementation is accepted:

1. Read the official Remote Settings record for the WASM runtime.
2. Read the official model registry and verify its current schema and artifact compression.
3. Pin the exact runtime glue and WASM binary from the same release.
4. Verify runtime/model major-version compatibility.
5. Implement the decompression and checksum verification required by each source.
6. Keep direct language directions only; do not silently pivot through English.

## PySide6 integration proof of concept

Host the official JavaScript/WASM engine inside a hidden Qt WebEngine page.
The application remains a Python/PySide6 desktop app; Qt WebEngine is only the
translation runtime host. Use a dedicated Web Worker so CPU inference never
blocks the PySide6 interface. A small loopback-only HTTP server may expose the
pinned runtime assets and already-installed model files to that page; the page
must not contact external hosts.

The official Firefox glue is vendored unchanged at
\`vendor/bergamot/bergamot-translator.js\`, pinned to Firefox commit
\`48d55cf7ec80093903e2ef7f58b61a84a22ef716\` (runtime \`v0.6.0+eea6e5a8\`).
Its MPL-2.0 notice and license are retained beside the file. The glue and WASM
binary must always be updated as a compatible pair.

The proof of concept must establish:

- Qt WebEngine can load the pinned local JS glue and WASM without remote requests.
- The engine can load one real Mozilla model package from the local model store.
- A Python-to-JavaScript bridge can submit text and return the translated text.
- Translation runs on CPU and does not require an NVIDIA GPU.
- The bridge can report load/translation errors and release worker resources.
- No translation text or model data is sent to a remote service.

If Qt WebEngine adds unacceptable installer size or cannot run reliably on
supported Windows systems, stop and compare a maintained Python/CTranslate2
adapter as a fallback. Do not adopt an unverified third-party package as the
default engine.

## Acceptance tests

1. Runtime initialization succeeds from bundled local files.
2. A model package can be downloaded, hash-verified, installed atomically, and
   loaded from disk.
3. Translate a fixed Chinese-to-English sample successfully.
4. Translate a fixed English-to-Chinese sample successfully.
5. Disable network access and repeat both translations successfully.
6. Missing directions produce a clear install-model prompt; no pivot occurs.
7. A corrupt or incompatible model is rejected without damaging installed data.
8. Closing the translation service releases the WebEngine page and worker.

## Current status

- Model catalog and gzip model-store parser: implemented against the published
  Google Cloud registry shape; live catalog compatibility and artifact checksums
  still need verification.
- Native Python extension adapter: experimental only; not selected for release.
- Native C++ build workflow: removed from this feature branch to avoid repeated
  long-running dependency builds.
- Official WASM runtime artifact: pinned in `vendor/bergamot/engine.lock.json`; verified build-time fetcher added. The binary is generated locally/at packaging time and is not committed to Git.
- Dedicated Bergamot Web Worker: initial implementation added at
  `vendor/bergamot/translation-worker.js`; it loads the pinned glue, accepts
  model buffers, and exposes direct-pair translation messages. It is not yet
  connected to a Python/Qt WebEngine host and has not run a real model.
- Real-model end-to-end translation: pending. The Qt WebEngine/WASM/Worker smoke test passes on the target Windows machine; it currently tests an empty WASM module, not Bergamot inference.
