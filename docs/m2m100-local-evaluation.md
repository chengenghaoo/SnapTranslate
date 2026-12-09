# M2M100 local CPU evaluation

This document covers model provenance, package construction, offline verification, and practical evaluation. The product-level model-selection rationale is recorded separately in [Translation model selection](translation-model-selection.md).

## Selected models

| Model | Product role | Upstream model | License |
| --- | --- | --- | --- |
| 418M INT8 | Default model | `facebook/m2m100_418M` | MIT |
| 1.2B INT8 | Optional larger model | `facebook/m2m100_1.2B` | MIT |

Pinned upstream revisions:

- 418M: `55c2e61bbf05dfb8d7abccdc3fae6fc8512fd636`
- 1.2B: `7b36184180524c1a1bbfa37f120a608046250b98`

Both packages are converted to CTranslate2 INT8 and run on CPU. The model binaries are not committed to the Git source tree.

## Build a model package

Install conversion-only dependencies when a package needs to be rebuilt:

```powershell
py -m pip install -e ".[translation-convert]"
```

The build script requires a pinned upstream commit SHA. See its built-in help for all supported options:

```powershell
py scripts/build_m2m100_package.py --help
```

The script downloads the selected upstream checkpoint, converts it to CTranslate2 INT8, writes package metadata and SHA-256 checksums, runs the package verifier, and creates a ZIP archive.

## Verify offline operation

Run the verifier against a built package:

```powershell
py scripts/verify_m2m100_package.py --package-dir "路径\到\模型包目录"
```

The verifier checks the package manifest, loads the CTranslate2 model and tokenizer, and runs representative Chinese, English, and Japanese translation cases while blocking network access. A successful verification confirms that the package can load and perform those test translations locally; it is not a comprehensive translation-quality certification.

## Benchmark translation behavior

Use the CPU benchmark script for repeatable local measurements:

```powershell
# Default multilingual smoke benchmark
py scripts/m2m100_cpu_benchmark.py

# Focused Chinese <-> Japanese semantic checks
py scripts/m2m100_cpu_benchmark.py --focus

# Broad language-routing coverage against English
py scripts/m2m100_cpu_benchmark.py --wide-languages
```

The benchmark records model load time, warm-up time, per-case latency, generated translations, and (on Windows) process working-set memory. Its short reference phrases are useful for regression checks, but they do not replace human review or a representative translation-quality dataset.

When comparing runs, keep the model package, thread count, machine load, and benchmark mode consistent. Record first-load time separately from steady-state inference time.

## OCR and translation are separate evaluations

OCR recognition quality should be measured with the OCR validation scripts and representative screenshots. Translation benchmark results do not establish OCR accuracy, and OCR character error rate does not establish translation quality.

## Distribution

The model catalog is `models/translation_catalog.json`. It is the source of truth for package identifiers, optional-model download URL, expected SHA-256, and package size. The optional 1.2B ZIP is distributed through the `m2m100-models-v1` GitHub Release; model binaries are not stored in the source repository.
