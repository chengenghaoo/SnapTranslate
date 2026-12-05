"""Build a pinned M2M100 checkpoint as a CPU INT8 CTranslate2 package."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert a pinned M2M100 checkpoint to CTranslate2 INT8."
    )
    parser.add_argument("--model-id", default="facebook/m2m100_1.2B")
    parser.add_argument("--revision", required=True, help="Pinned 40-character Hugging Face commit SHA.")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "m2m100-1.2b-int8")
    parser.add_argument("--local-files-only", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if len(args.revision) != 40 or any(c not in "0123456789abcdef" for c in args.revision):
        raise SystemExit("--revision 必须是 40 位小写十六进制 commit SHA")
    try:
        import ctranslate2
        from huggingface_hub import snapshot_download
    except ImportError as exc:
        print('缺少转换依赖，请运行：py -m pip install -e ".[translation-convert]"', file=sys.stderr)
        print(exc, file=sys.stderr)
        return 2

    output = args.output.resolve()
    if output.exists():
        shutil.rmtree(output)
    model_dir = output / "model"
    tokenizer_dir = output / "tokenizer"
    tokenizer_dir.mkdir(parents=True)
    print(f"获取固定版本：{args.model_id}@{args.revision}", flush=True)
    snapshot = Path(snapshot_download(
        repo_id=args.model_id,
        revision=args.revision,
        local_files_only=args.local_files_only,
    ))
    for path in snapshot.iterdir():
        if path.is_file() and path.name not in {"pytorch_model.bin", "model.safetensors"}:
            shutil.copy2(path, tokenizer_dir / path.name)
    converter = shutil.which("ct2-transformers-converter")
    if converter is None:
        raise RuntimeError("找不到 ct2-transformers-converter，请安装 translation-convert extra")
    subprocess.run([
        converter,
        "--model", str(snapshot),
        "--output_dir", str(model_dir),
        "--quantization", "int8",
        "--force",
    ], check=True)
    readme = snapshot / "README.md"
    if readme.is_file():
        shutil.copy2(readme, output / "UPSTREAM_MODEL_CARD.md")
    metadata = {
        "schema_version": 1,
        "model_id": "m2m100-1.2b-int8",
        "label": "M2M100 1.2B INT8",
        "upstream_model": args.model_id,
        "upstream_revision": args.revision,
        "runtime": "CTranslate2",
        "runtime_version": ctranslate2.__version__,
        "compute_type": "int8",
        "device": "cpu",
        "license": "See upstream model card and included license files.",
    }
    (output / "package.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "status": "success",
        "package": str(output),
        "model_id": metadata["model_id"],
        "runtime": metadata["runtime"],
        "runtime_version": metadata["runtime_version"],
        "compute_type": "int8",
    }, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
