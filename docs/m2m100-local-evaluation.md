# M2M100 418M — Local CPU Evaluation

## Evaluation decision

The proposed product architecture is:

- **Default multilingual base model:** M2M100 418M, installed on first launch after user consent.
- **Optional specialist packages:** keep both existing OPUS-MT directions unchanged:
  - Chinese → English
  - English → Chinese
- **Future optional quality model:** Hy-MT2 1.8B, evaluated separately.

Do not change the default engine or remove the OPUS-MT packages until the M2M100 evaluation is accepted.

## Upstream model

- Repository: https://huggingface.co/facebook/m2m100_418M
- Pinned revision: `55c2e61bbf05dfb8d7abccdc3fae6fc8512fd636`
- License: MIT
- Architecture: M2M100, 418M parameters, 100 languages
- CTranslate2 supports M2M100 conversion and CPU inference.
- The upstream repository contains two large weight formats. The evaluation builder downloads only `pytorch_model.bin` and the tokenizer/configuration assets, not the duplicate Rust weights.
- Expected upstream checkpoint download: approximately 1.94 GB.
- Expected converted INT8 package: approximately 450–500 MB; actual ZIP size must be measured locally.

## Build on Windows

Run from the repository root in the existing project virtual environment:

```powershell
py -m pip install -e ".[translation-convert]"
py scripts/build_m2m100_test_package.py
```

The builder pins the upstream revision, converts it to CTranslate2 INT8, includes tokenizer assets, model card, MIT license, NOTICE, and package metadata. The generated files stay under `artifacts/m2m100-evaluation` and are not committed to Git.

If the download is interrupted, rerun the same command. Hugging Face Hub uses its local cache; do not delete the cache directory unless intentionally starting over.

## Run the CPU benchmark

After the package builder succeeds:

```powershell
py -m pip install -e ".[translation-ctranslate2]"
py scripts/m2m100_cpu_benchmark.py
```

The benchmark tests these direct directions without English pivot:

- zh → en
- en → zh
- zh → ja
- ja → zh
- en → ja
- ja → en

It records model load time, warm-up time, per-case translation time, and (on Windows) the process working set in `artifacts/m2m100-evaluation/benchmark.json`.

The first load and warm-up are reported separately. Compare steady-state per-case times, not the first request alone.

## Acceptance checklist

1. Builder completes and reports the actual ZIP size and SHA-256.
2. CTranslate2 loads the model on CPU with INT8.
3. All six language directions return non-empty output.
4. Human review finds no language-direction failure or systematic language confusion.
5. CPU latency and memory usage are acceptable on the target 16 GB Windows PC.
6. After download, disconnect the network and rerun the benchmark successfully.

The benchmark is an engineering smoke test, not a complete translation-quality score. We will review the outputs together and add a larger, fixed evaluation corpus before deciding whether M2M100 should become the default model.
