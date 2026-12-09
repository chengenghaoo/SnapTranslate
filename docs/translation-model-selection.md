# Translation model selection

This document records the product's model-selection decision and the reasoning behind it. It is an architecture decision record, not a step-by-step model evaluation guide.

## Final product decision

SnapTranslate ships with one default translation model and offers one optional larger model:

| Model | Product role | Runtime | Installation |
| --- | --- | --- | --- |
| M2M100 418M INT8 | Default multilingual model | CTranslate2 CPU INT8 | Included in the Windows installer |
| M2M100 1.2B INT8 | Optional higher-capacity model | CTranslate2 CPU INT8 | Installed only when the user requests it |

Both models use the same M2M100 tokenizer and inference path. Translation runs locally after the required model package has been installed. The application does not call an online translation API and does not use English as an intermediate pivot language.

## Why this architecture

- **One model family:** a shared tokenizer and runtime reduce application and model-manager complexity.
- **CPU-first execution:** INT8 inference avoids making a dedicated NVIDIA GPU a product requirement.
- **Predictable installation:** the default model is available immediately after installation; the larger package is user-initiated.
- **Offline operation:** model packages are verified locally and can be used without a network connection after installation.
- **Explicit language support:** unsupported language directions should be reported rather than silently routed through another language.

## Retired candidates

The following candidates are not part of the current product architecture:

- Argos Translate
- OPUS-MT / Marian
- Mozilla Bergamot
- The previously explored Hy-MT2 / llama.cpp route

Their experimental providers and packaging paths are not part of the active application.

## Model provenance and package verification

The upstream model identifiers, pinned revisions, licenses, package build commands, and offline verification procedure are maintained in [M2M100 local CPU evaluation](m2m100-local-evaluation.md).

The model catalog at `models/translation_catalog.json` is the source of truth for package metadata and optional-model download verification values. Model binaries are distributed separately from the Git source tree.
