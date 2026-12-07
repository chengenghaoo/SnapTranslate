# Translation model selection

## Final product decision

SnapTranslate provides exactly two offline translation models:

| Model | Product role | Runtime |
| --- | --- | --- |
| M2M100 418M INT8 | Default multilingual base model | CTranslate2 CPU INT8 |
| M2M100 1.2B INT8 | Optional higher-accuracy model | CTranslate2 CPU INT8 |

Both models use the same M2M100 tokenizer/runtime path and support the same multilingual interface. The 1.2B package is installed only when the user chooses it. No English-pivot fallback is used.

## Why this architecture

- One multilingual model family keeps the application and package manager simpler.
- CPU INT8 avoids requiring an NVIDIA GPU.
- Model packages are separate from the application and can be installed on demand.
- Installed models are verified locally and run without a network connection.
- The default model remains small enough to be the standard starting point; the larger model is optional.

## Retired candidates

Argos Translate, OPUS-MT/Marian, Mozilla Bergamot, and the previously discussed Hy-MT2/llama.cpp route are not part of the current product architecture. Their old experimental providers and packaging scripts have been removed from the active codebase.

## Model provenance

- 418M: `facebook/m2m100_418M`, pinned revision `55c2e61bbf05dfb8d7abccdc3fae6fc8512fd636`, MIT.
- 1.2B: `facebook/m2m100_1.2B`, pinned revision `7b36184180524c1a1bbfa37f120a608046250b98`, MIT.

Model package metadata and download verification values are maintained in `models/translation_catalog.json`. The ZIP itself is distributed through a GitHub Release and is not stored in the Git source tree.
