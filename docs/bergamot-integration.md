# Firefox Translations / Bergamot integration

## Decision

SnapTranslate will use Mozilla Firefox Translations (Bergamot) as the standard
translation package provider.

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

These are model-weight sizes only; vocabulary and shortlist files add to the
download and installed size. The current registry does not publish direct
Chinese ↔ Japanese entries. SnapTranslate must not pretend those directions
are available and must not route them through English.

## Licensing

Mozilla's current translations project identifies the released model files as
MPL-2.0. The Bergamot translator source is also MPL-2.0. Redistribution still
requires keeping applicable license and copyright notices. Each downloaded
model receives a local manifest recording provider, direction, architecture,
release status, model hash, and license.

The SnapTranslate repository's own license is a separate project decision. Do
not assume the Mozilla license automatically applies to SnapTranslate's own
source code or unrelated third-party dependencies.

## Runtime selection

The preferred integration is the upstream Bergamot C++ engine through its
Python bindings. The upstream source contains a CMake/MSVC build path and
exposes Python service, model-loading, and translation APIs. This avoids adding
QtWebEngine solely to host a WebAssembly runtime.

A dedicated Windows/Python 3.13 GitHub Actions workflow is being used to verify
that the native extension can be built and loaded. It pins the Bergamot source
revision and updates its vendored pybind11 submodule to a Python 3.13-compatible
release for the build. The first smoke test initializes the native service
without downloading a model.

The current CI build targets AVX2 for the build-host smoke test. This is not yet
the final distribution strategy: before shipping, SnapTranslate must either
provide CPU-compatible builds or select a compatible binary at runtime. The
installer must not assume every Windows computer supports AVX2.

## Implementation stages

1. Parse Mozilla's live registry and select one stable model per direct pair.
2. Download all model artifacts on demand, decompress them, verify SHA-256
   where Mozilla publishes a checksum, and install atomically per direction.
3. Build and validate the native Bergamot runtime for Windows/Python 3.13.
4. Generate the native model configuration from the installed artifact manifest
   and connect the runtime to SnapTranslate's translation provider interface.
5. Connect model refresh, download progress, installed state, and retry UI.
6. Benchmark translation quality, cold load, warm latency, memory, and offline
   behavior before removing the Argos fallback.

The model catalog and local store are implemented in
src/snaptranslate/core/translation/bergamot_model_store.py. The inference
runtime and Settings UI are not yet marked complete.
