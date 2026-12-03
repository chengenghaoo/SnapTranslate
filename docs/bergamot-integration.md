# Firefox Translations / Bergamot integration

## Runtime adapter

SnapTranslate loads the native \`_bergamot\` extension lazily. The loader locates
the installed extension through Python distribution metadata and deliberately
avoids importing upstream \`bergamot/__init__.py\`: that initializer constructs
a global repository object which may refresh a model registry during import.
SnapTranslate must not perform hidden network access when translating offline.

For each installed direct language direction, the adapter generates
\`config.bergamot.yml\` from the local manifest and verified artifact filenames.
It supports separate source/target vocabularies and shared vocabularies, chooses
the quantization setting from the model filename, and caches the loaded model.
No pivot translation is performed.

The native adapter is implemented in
\`src/snaptranslate/core/translation/bergamot_engine.py\`. It is not yet wired
into the desktop UI; the Argos adapter remains active until native runtime
packaging and end-to-end model tests pass.

## Native runtime CI

The Windows/Python 3.13 build workflow now runs on the runtime feature branch
and on pull requests to main. It builds the pinned upstream C++ extension,
initializes its service, and uploads the wheel as a short-lived CI artifact.
The current CI build is AVX2-targeted and is only a build-host validation, not
yet a universal Windows distribution. A portable CPU build or CPU-feature
selection is still required before release.

## Model configuration

The runtime config is generated locally after a model direction is downloaded.
The model, vocabularies, and shortlist must all exist in the manifest directory.
The model file suffix determines the supported GEMM precision:
\`alphas\` uses \`int8shiftAlphaAll\`; other current Firefox model files use
\`int8shiftAll\`.

## Current scope

- Model registry and independent model storage: implemented.
- Native Bergamot adapter and local config generation: implemented with mocked
  runtime tests.
- Native Windows build and real-model translation: pending CI and integration
  acceptance.
- Settings UI and default-engine switch: pending.
