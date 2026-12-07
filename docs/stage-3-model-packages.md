# Stage 3 — Translation package pipeline

## Implemented

- Versioned catalog with pinned immutable upstream revisions and per-model license.
- Build script converts a pinned OPUS-MT checkpoint to CTranslate2 INT8 and emits a ZIP, SHA-256 sidecar, and catalog entry.
- Each archive includes the upstream model card when supplied, a generated attribution NOTICE, and the complete license text for the declared license.
- HTTPS-only package downloader with byte progress and cancellation.
- SHA-256 and optional exact-size verification before extraction.
- ZIP traversal/symlink, file-count, and expanded-size protections.
- Package metadata validation and atomic install with backup rollback.
- Installed-model discovery and validated single-direction removal.
- CTranslate2 reads model-specific tokenizer prefix metadata. English → Chinese
  requires the OPUS-MT target prefix `>>cmn_Hans<<`.

## Pinned upstreams

| Direction | Model | Revision | License |
|---|---|---|---|
| Chinese → English | Helsinki-NLP/opus-mt-zh-en | cf109095479db38d6df799875e34039d4938aaa6 | CC-BY-4.0 |
| English → Chinese | Helsinki-NLP/opus-mt-en-zh | f262679c3e5af05c48745d6dc6c21b3a538cf1b7 | Apache-2.0 |

## Build packages

Run from the repository root in the project virtual environment:

```powershell
py -m pip install -e ".[translation-convert]"
py scripts/build_translation_packages.py --model-id Helsinki-NLP/opus-mt-zh-en --source zh --target en --revision cf109095479db38d6df799875e34039d4938aaa6 --license CC-BY-4.0 --label "中文 → 英文"
py scripts/build_translation_packages.py --model-id Helsinki-NLP/opus-mt-en-zh --source en --target zh --revision f262679c3e5af05c48745d6dc6c21b3a538cf1b7 --license Apache-2.0 --label "英文 → 中文" --source-prefix ">>cmn_Hans<<"
```

The build downloads the corresponding license text from its canonical publisher
and includes it with the model card and generated attribution notice. The build
machine therefore needs access to Hugging Face and the license publisher.
The output archives are written under `artifacts/translation-packages`.
Model binaries are not committed to Git.

## Publishing boundary

`models/translation_catalog.json` intentionally has null archive URLs and
hashes. No package can be downloaded until its built ZIP is uploaded to the
chosen HTTPS object store/CDN and the actual URL, SHA-256, and byte size are
added to the catalog. This prevents shipping made-up URLs or hashes.

## Runtime API

```python
from pathlib import Path
from snaptranslate.core.translation.translation_model_manager import TranslationModelManager

manager = TranslationModelManager(Path("user-data/models"), Path("models/translation_catalog.json"))
manager.list_models()
manager.installed_models()
manager.install("opus-mt-zh-en", progress_callback=lambda done, total: print(done, total))
```

The manager is Qt-independent; the Settings UI should call it from a worker
thread in the later UI-integration stage. Translation never downloads a model
automatically.

## Acceptance

Automated tests cover download progress, cancellation, SHA mismatch, unsafe
archive paths, idempotency, installed inventory, and safe removal. Actual
package building and disconnected zh ↔ en inference still require Windows
acceptance before Stage 3 is complete.
