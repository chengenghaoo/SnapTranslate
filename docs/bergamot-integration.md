# Firefox Translations / Bergamot integration

## Decision

SnapTranslate will use Mozilla Firefox Translations (Bergamot) as the standard
translation package provider. Argos remains only as a temporary legacy baseline
until the Bergamot runtime passes local acceptance tests.

- Translation weights are never bundled into the base installer.
- A model is downloaded only after the user selects one direct language pair.
- A reverse direction is a separate model.
- No English pivot is allowed. If the exact direct pair is absent, the UI reports
  that it is unavailable.
- Model files are stored under the user's local application data directory,
  separately from the application installation.
- The model catalog is refreshed online; installed models are usable offline.

## Official registry findings (2026-12-03)

The current Mozilla model registry publishes individual direction entries and
artifact URLs. Stable entries are selected by release status, preferring
Desktop release models and then the highest-quality available architecture.

The current registry includes direct models for:

| Direction | Current stable architecture | Model weight size (uncompressed) |
| --- | --- | ---: |
| Chinese → English | base | about 59.5 MB |
| English → Chinese | base-memory | about 43.8 MB |
| Japanese → English | base | about 59.5 MB |
| English → Japanese | base-memory | about 43.8 MB |

These are the model-weight sizes only; vocabulary and shortlist files add to the
download and installed size. The Mozilla registry currently does not publish
direct Chinese ↔ Japanese entries. SnapTranslate must not pretend those
directions are available and must not route them through English. A future
separate provider/model can supply those directions after independent review.

## Licensing

Mozilla's current mozilla/translations project documentation identifies the
released model files as MPL-2.0. The Bergamot translator source is also MPL-2.0.
Redistribution still requires keeping the applicable license and copyright
notices. Each downloaded model receives a local manifest recording provider,
direction, architecture, release status, model hash, and license.

The SnapTranslate repository's own license is a separate project decision. Do
not assume the Mozilla license automatically applies to SnapTranslate's own
source code or to unrelated third-party dependencies.

## Implementation stages

1. Parse Mozilla's live registry and select one stable model per direct pair.
2. Download all model artifacts on demand, decompress them, verify the model
   SHA-256, and install atomically in a per-direction directory.
3. Build and validate the Bergamot inference runtime for Windows/Python 3.13.
4. Connect the runtime to the translation provider interface and settings UI.
5. Benchmark translation quality, cold load, warm latency, memory, and offline
   behavior before removing the Argos fallback.

The model catalog and local store are implemented in
src/snaptranslate/core/translation/bergamot_model_store.py. The inference
runtime and UI wiring are intentionally not marked complete yet.


## Windows runtime compatibility checkpoint

The upstream Python package on PyPI is an early-stage binding. Its latest
published release is 0.4.5 from June 2022 and the published wheels shown on
PyPI do not include Windows or CPython 3.13 builds. Therefore, SnapTranslate
does not add it as a normal pip dependency yet. The next stage is to validate a
native Windows build from the upstream C++ source in GitHub Actions. If that
cannot be built and tested reliably, the fallback is the official Bergamot
WebAssembly runtime embedded in the PySide6 application. The model catalog and
store are independent of this runtime choice.
