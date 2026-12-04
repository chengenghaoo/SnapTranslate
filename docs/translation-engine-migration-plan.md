# Translation Engine Migration Plan

## Goal

Replace the experimental Mozilla Bergamot/WASM translation path with a smaller,
Python-native, CPU-first translation architecture while preserving the existing
PySide6 user experience and PaddleOCR pipeline.

The application-facing contract will be a provider-neutral `TranslationEngine`.
The UI and Qt workers must not import CTranslate2, llama.cpp, Hugging Face, or
provider-specific model managers.

## Target architecture

```text
PySide6 UI
  └─ TranslationWorker
       └─ TranslationEngine (provider-neutral contract)
            ├─ CTranslate2Engine (default)
            │    └─ OPUS-MT direction packages (INT8)
            └─ LlamaCppEngine (optional high-precision provider; later phase)
                 └─ Hy-MT2 GGUF Q4_K_M package
       └─ TranslationModelManager
            ├─ catalog / package metadata
            ├─ download with progress and cancellation
            ├─ SHA-256 verification
            ├─ safe extraction and atomic install
            └─ installed-model inventory
```

The shared abstraction is the application interface, not a requirement that
every model use the same inference runtime. GGUF files must not be passed to
CTranslate2: the optional Hy-MT2 GGUF package will use a separate llama.cpp
provider behind the same engine contract.

## Keep unchanged

- PySide6 application shell, screenshot overlay, global screenshot hotkey,
  text translation page, and existing visual layout.
- PaddleOCR implementation, OCR models, OCR worker, and OCR validation corpus.
- Screenshot capture and OCR-to-translation workflow.
- QThread-based background execution; model inference must never run on the UI
  thread.
- Python 3.13 x64 and Windows-first / CPU-first support.
- User data and downloaded models remain outside the application installation
  directory. Model weights are not committed to Git.
- Direct translation only. Never silently pivot through English.

## Replace or retire

- Replace `ArgosTranslationEngine` and its UI-facing usage with the
  provider-neutral `TranslationEngine` contract and CTranslate2 implementation.
- Replace `ArgosPackageManager` and the current Argos settings workflow with a
  provider-neutral model catalog and package manager.
- Retire Bergamot inference, model-store, WASM/Worker/WebEngine smoke scripts,
  runtime-fetch scripts, and their provider-specific tests only after the new
  path has equivalent coverage and acceptance evidence.
- Remove Argos and Bergamot optional dependencies and stale setup instructions
  only after no application path or supported test requires them.

## Standard translation packages: OPUS-MT + CTranslate2

Each direction is a separate package and must be installed explicitly. Initial
acceptance directions are Chinese → English and English → Chinese. Japanese
directions can be added after their exact model IDs, revisions, licenses,
tokenizers, sizes, and quality are checked.

For each package, pin and record:

- upstream model repository and immutable revision / commit;
- source and target language codes;
- CTranslate2 conversion version and quantization mode (INT8);
- all model and tokenizer assets required at runtime;
- upstream license identifier and required attribution text;
- download size, installed size, SHA-256 for every downloaded artifact;
- package manifest schema version.

The conversion pipeline must be reproducible. It must not assume every OPUS-MT
repository has identical tokenizer files or licensing. Confirm that the selected
Hugging Face checkpoint converts and runs with the pinned CTranslate2 version
on Windows/Python 3.13 before publishing its package.

## Optional high-precision package: Hy-MT2

Hy-MT2-1.8B Q4_K_M is a separate optional model family and runtime:

- package format: GGUF;
- runtime: llama.cpp (CPU-capable build);
- package remains optional and is not downloaded during initial setup;
- model license, exact upstream revision, GGUF provenance, quantization
  procedure, redistribution rights, download size, RAM use, and CPU performance
  must be verified before distribution.

Do not attempt to load GGUF through CTranslate2 or convert it as part of the
standard OPUS-MT package pipeline. It implements the same provider-neutral
translation contract through its own adapter.

## Provider-neutral contracts

The shared interface is defined in
`src/snaptranslate/core/translation/engine.py`:

- `TranslationEngine.translate(text, source, target) -> str`
- `TranslationEngine.available_directions() -> set[(source, target)]`

Language detection is shared in `language.py`. The Argos provider remains
available and continues to power the existing UI during migration. The new
CTranslate2 provider is isolated and loads only complete local direction
packages; it does not download models, contact a network service, or pivot
through another language.

The model-manager contract to be implemented in Stage 3 remains:

- `TranslationModelManager.list_models()`
- `TranslationModelManager.install(model_id, progress_callback, cancel_token)`
- `TranslationModelManager.remove(model_id)`
- `TranslationModelManager.installed_models()`

The engine must reject missing direct directions with an actionable error. Empty
input and same-language input return without loading a model. Model loading is
lazy and cached per installed direction. Provider-specific exceptions are
translated into stable user-facing errors at the adapter boundary.

## Settings and user experience

- The Settings page lists each supported direction and its installed/download
  state, package size, and provider label.
- The default experience provides Chinese ↔ English after the two standard
  packages are installed. If a package is missing, show a clear install action;
  do not trigger an implicit download during translation.
- Other directions are opt-in downloads.
- High-precision translation is visibly marked optional and large; it must not
  be confused with the lightweight standard language packages.
- Downloads run off the UI thread, report progress, support cancellation, verify
  hashes, and install atomically. Failed downloads must not damage an existing
  working package.
- Translation remains fully offline after the selected packages are installed.

## Migration sequence and gates

### Stage 0 — architecture and migration boundary

- Record this plan and create a dedicated feature branch.
- No application runtime or dependency changes in this stage.
- Confirm the branch CI baseline before implementation.

### Stage 1 — CTranslate2 proof of compatibility

- Add a pinned CTranslate2 dependency as an optional translation extra.
- Add a minimal conversion / inference smoke script for one OPUS-MT direction.
- Verify the exact Python 3.13 Windows wheel, tokenizer assets, CPU inference,
  and offline second run.
- Do not delete or disconnect the currently working Argos path yet.
- Gate: real local zh → en translation succeeds on Windows CPU and the result
  is reviewed for meaning, not merely non-empty output.

### Stage 2 — provider-neutral engine contract

- Add the engine protocol, language detection shared by providers, and
  CTranslate2 adapter.
- Add unit tests with fake runtime objects; test direct-only routing, empty
  input, same-language input, missing model errors, and model cache behavior.
- Keep the current UI wired to Argos until the adapter contract is stable.

### Stage 3 — reproducible OPUS-MT packages and model manager

- Build pinned zh → en and en → zh INT8 packages.
- Add package manifests, hashes, license notices, safe downloads, cancellation,
  atomic installation, and installed-model discovery.
- Add tests for corrupted downloads, incomplete packages, interrupted installs,
  existing-package preservation, and no implicit network access.
- Gate: both directions run on CPU with network disconnected after installation.

### Stage 4 — switch UI and remove legacy paths

- Change the Qt workers to depend only on the provider-neutral engine.
- Change the Settings model manager to the provider-neutral package manager.
- Preserve screenshot OCR, text translation, global hotkey, and current UI.
- Switch the default provider to CTranslate2 only after Stage 3 acceptance.
- Remove Argos/Bergamot runtime code, scripts, dependencies, and obsolete tests
  only after replacement tests and Windows acceptance pass.

### Stage 5 — optional Hy-MT2 provider

- Verify license, revision, GGUF source, llama.cpp Windows CPU runtime, RAM
  footprint, and representative translation quality.
- Implement a separate adapter using the same engine contract.
- Keep its package optional and independently managed.
- Gate: prove the app can switch providers without changing UI or worker code.

### Stage 6 — release hardening

- Run the full unit suite and CI on Windows.
- Run manual tests on the reference PC (CPU, 16 GB RAM, AMD GPU not required).
- Test clean install, model download, offline restart, both translation
  directions, screenshot translation, text translation, cancellation, and
  corrupted-package recovery.
- Update README, setup instructions, licenses/attributions, and packaging docs.
- Merge to main only after all automated and user acceptance gates pass.

## Risks and explicit non-goals

- A CTranslate2 wheel existing for Python 3.13 does not by itself prove that a
  specific OPUS-MT checkpoint and tokenizer work. Stage 1 must verify the full
  path.
- Model size and translation quality vary by direction; do not promise equal
  quality or package sizes before measuring.
- OPUS-MT licenses are repository-specific; never apply one direction's license
  to the whole family.
- Hy-MT2's GGUF quantization and license claims must be checked against the
  exact source revision before redistribution.
- No silent English pivot, cloud translation fallback, automatic model download,
  or requirement for an NVIDIA GPU.
- This plan does not change OCR or the UI.
