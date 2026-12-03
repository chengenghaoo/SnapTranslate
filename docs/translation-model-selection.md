# Translation model selection and evaluation

## Product constraints

- Windows desktop application, Python 3.13, CPU-first, 16 GB RAM reference machine.
- Chinese, English, and Japanese are the initial languages.
- Main application and translation weights must be installed separately.
- Users install only the translation directions they need.
- Installed models must run without a network connection.
- Public GitHub distribution is planned, so every model's exact upstream revision and license must be recorded before it is offered.

## Candidate review

### OPUS-MT / Marian

OPUS-MT is the first candidate family to evaluate for a direction-specific design. It avoids forcing every user to download one large multilingual model. However, model licenses vary by repository and direction. For example, the current Hugging Face cards list CC-BY-4.0 for `Helsinki-NLP/opus-mt-zh-en` and Apache-2.0 for `Helsinki-NLP/opus-mt-en-zh`. These are examples, not blanket licenses for all OPUS-MT models.

For the initial repository checks, `Helsinki-NLP/opus-mt-zh-en` is marked CC-BY-4.0, `Helsinki-NLP/opus-mt-en-zh` is marked Apache-2.0, and `Helsinki-NLP/opus-mt-ja-en` is marked Apache-2.0. CC-BY-4.0 can allow commercial reuse with attribution and other license conditions; the app must ship the required notices. The exact English → Japanese and direct Chinese ↔ Japanese model IDs still need verification. These Hugging Face Transformers checkpoints are not automatically the same artifacts as Argos/CTranslate2 packages.\n\nFor each candidate direction, record:
- exact model repository and immutable revision;
- license identifier and required attribution;
- total download size and installed size;
- CPU model load time, warm-up time, and median latency;
- translation quality on the same held-out test set.

### NLLB-200 distilled 600M

Do not include this model in the public/commercial candidate list by default. Its upstream model card declares CC-BY-NC-4.0, which is non-commercial. A quantized conversion inherits that upstream restriction. It can remain a research comparison only if the project is strictly non-commercial and all terms are followed.

## Initial direction matrix

Evaluate directions independently; do not assume a reverse direction or an English-pivot route has the same quality.

| Direction | First candidate | Status |
| --- | --- | --- |
| Chinese → English | OPUS-MT direction-specific model | Candidate; verify exact license/revision |
| English → Chinese | OPUS-MT direction-specific model | Candidate; verify exact license/revision |
| Japanese → English | OPUS-MT direction-specific model | Candidate; verify exact license/revision |
| English → Japanese | OPUS-MT direction-specific model | Candidate; verify exact license/revision |
| Chinese → Japanese | Direct model preferred; pivot only as fallback | Availability and quality unverified |
| Japanese → Chinese | Direct model preferred; pivot only as fallback | Availability and quality unverified |

## Benchmark protocol

Use the same fixed test corpus for every candidate. The first small review corpus is stored at `tests/data/translation_benchmark.json` and covers all six directions. Run `py scripts/translation_benchmark.py` after installing one or more language directions; it writes actual output, route, latency, and errors to `artifacts/translation_benchmark/report.json`. The current corpus is a smoke-test starting point and must be expanded with longer paragraphs, product names, numbers, punctuation, and mixed Latin/CJK text before model acceptance. Keep reference translations separate from model prompts.

For each direction, record:
1. exact match is not required; a reviewer scores meaning preservation, fluency, terminology, and omissions on a 1–5 scale;
2. median and p95 latency after warm-up;
3. cold model load time;
4. peak process memory;
5. model download and installed sizes;
6. whether translation succeeds with network disconnected.

Do not select a model from one anecdotal sentence. Keep the corpus and score sheet in version control so later model updates can be compared.

## Packaging and model management decisions

- Keep model files outside the application installation directory, under a versioned per-user model directory.
- Store a manifest for every installed model: provider, model ID, revision, source/target codes, license, file hashes, and install date.
- Download to a temporary directory, verify hashes, then atomically move into the model directory.
- Never overwrite a working model until the replacement has passed validation.
- Model downloads are explicit user actions. Show progress, size, and cancellation; never download all directions automatically.
- The inference backend must be behind a provider interface so Argos can be replaced without changing the UI.
