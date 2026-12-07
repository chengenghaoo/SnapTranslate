# M2M100 local CPU evaluation

## Product decision

M2M100 is the only translation model family used by SnapTranslate.

- **M2M100 418M INT8** is the default base model.
- **M2M100 1.2B INT8** is an optional higher-accuracy model.
- Both run through CTranslate2 using CPU INT8.
- Users can choose to install the larger model from Settings; the app does not silently download it.
- Once installed, translation works offline without an API or English pivot.

## Upstream provenance

| Model | Upstream | Revision | License |
| --- | --- | --- | --- |
| 418M | `facebook/m2m100_418M` | `55c2e61bbf05dfb8d7abccdc3fae6fc8512fd636` | MIT |
| 1.2B | `facebook/m2m100_1.2B` | `7b36184180524c1a1bbfa37f120a608046250b98` | MIT |

## Build and verify

Install conversion-only dependencies when building a package:

```powershell
py -m pip install -e ".[translation-convert]"
py scripts/build_m2m100_package.py --help
```

Verify a built package on CPU with network access blocked:

```powershell
py scripts/verify_m2m100_package.py --package-dir "路径\到\模型包目录"
```

The verifier checks the package manifest, loads the CTranslate2 model and tokenizer, then runs representative Chinese, English, and Japanese translations while blocking network connections.

## Distribution

The model catalog is `models/translation_catalog.json`. The 1.2B ZIP is distributed from the `m2m100-models-v1` GitHub Release. The catalog records the exact URL, SHA-256, and byte size. Model binaries are not committed to Git.

## Reference-machine acceptance

The product is CPU-first and should not require a dedicated GPU. The current development reference machine has 16 GB RAM and an AMD Radeon GPU; GPU acceleration is not part of the runtime requirement. Always verify both package loading and real offline translation before publishing a new model package.
