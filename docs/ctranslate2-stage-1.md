# CTranslate2 Stage 1: OPUS-MT compatibility proof

## Purpose

Prove that the selected standard translation stack can convert one OPUS-MT
checkpoint to INT8 and run a real translation on Windows x64 / Python 3.13
using CPU only. This is an isolated developer experiment; the application
continues to use its existing provider until later migration gates pass.

## Selected proof model

- Repository: `Helsinki-NLP/opus-mt-zh-en`
- Direction: Chinese → English
- License shown by the upstream model card: CC-BY-4.0
- Upstream preprocessing: normalization + SentencePiece
- Model card benchmark: Tatoeba-test.zho.eng BLEU 36.1 / chr-F 0.548
- The model's source checkpoint includes multiple framework formats. The smoke
  script downloads only the PyTorch checkpoint and required tokenizer/config
  files rather than the full repository snapshot.
- The requested revision defaults to `main` for this initial compatibility
  experiment. The resolved Hugging Face snapshot is printed in the report.
  Before publishing a language package, replace this with an immutable full
  commit SHA and record hashes and attribution.

## Dependencies

The base application dependencies remain unchanged.

- `translation-ctranslate2`: runtime inference, Marian tokenizer, SentencePiece,
  and Hugging Face snapshot download support.
- `translation-convert`: the same components plus PyTorch, required by the
  Transformers checkpoint converter. This larger developer-only extra is not
  part of the default application install.

CTranslate2 4.9.1 publishes a CPython 3.13 Windows x64 wheel. Its upstream
documentation lists MarianMT among the supported Transformers architectures and
supports INT8 conversion and CPU execution.

## Run on Windows

From the repository root in PowerShell:

```powershell
py -m pip install -e ".[translation-convert]"
py scripts/ctranslate2_opus_smoke.py
```

The first run downloads the selected upstream checkpoint files and converts
them into `artifacts/ctranslate2/opus-mt-zh-en/`. The generated files are local
artifacts and must not be committed.

After a successful first run, disconnect the network and run:

```powershell
py scripts/ctranslate2_opus_smoke.py --local-files-only
```

This checks that the cached upstream snapshot and converted model can be used
without contacting Hugging Face. It does not yet test a packaged end-user model
download; that belongs to the model-manager stage.

## Acceptance gate

Record the JSON output and verify:

1. `status` is `success`, with a non-empty English translation.
2. `device` is `cpu` and `compute_type` is `int8`.
3. The first run works on the target Windows / Python 3.13 machine.
4. The second run succeeds with network disconnected and
   `--local-files-only`.
5. The translation preserves the meaning of the fixed Chinese sample.
6. Capture conversion duration, first-load duration, warm translation latency,
   model disk size, and peak memory before comparing it with Bergamot.

A passing GitHub unit-test workflow is not evidence that the model itself has
run. The real model smoke test must be executed on Windows by the developer.
