"""Build and verify a pinned M2M100 checkpoint as a CPU INT8 package."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKENIZER_FILES = (
    "config.json",
    "generation_config.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "vocab.json",
    "sentencepiece.bpe.model",
    "README.md",
    "LICENSE",
    "LICENSE.txt",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert a pinned M2M100 checkpoint to a verified CPU INT8 package."
    )
    parser.add_argument("--model-id", default="facebook/m2m100_418M")
    parser.add_argument("--package-id", default=None)
    parser.add_argument(
        "--revision",
        required=True,
        help="Pinned 40-character Hugging Face commit SHA.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
    )
    parser.add_argument("--local-files-only", action="store_true")
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_manifest(package_dir: Path) -> None:
    files = {
        path.relative_to(package_dir).as_posix(): sha256_file(path)
        for path in sorted(package_dir.rglob("*"))
        if path.is_file() and path.name != "files.sha256.json"
    }
    (package_dir / "files.sha256.json").write_text(
        json.dumps(files, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    args = parse_args()
    if len(args.revision) != 40 or any(
        char not in "0123456789abcdef" for char in args.revision
    ):
        raise SystemExit("--revision 必须是 40 位小写十六进制 commit SHA")
    try:
        import ctranslate2
        from huggingface_hub import snapshot_download
    except ImportError as exc:
        print(
            '缺少转换依赖，请运行：py -m pip install -e ".[translation-convert]"',
            file=sys.stderr,
        )
        print(exc, file=sys.stderr)
        return 2

    package_id = args.package_id or (
        "m2m100-418m-int8" if args.model_id.endswith("_418M")
        else "m2m100-1-2b-int8"
    )
    package_label = (
        "M2M100 418M INT8" if args.model_id.endswith("_418M")
        else "M2M100 1.2B INT8"
    )
    output = (args.output or (ROOT / "artifacts" / package_id)).resolve()
    if output.exists():
        shutil.rmtree(output)
    model_dir = output / "model"
    tokenizer_dir = output / "tokenizer"
    tokenizer_dir.mkdir(parents=True)
    print(f"获取固定版本：{args.model_id}@{args.revision}", flush=True)

    # Download only the Transformers checkpoint and tokenizer assets. In
    # particular, do not fetch the unused Rust checkpoint from the HF repo.
    snapshot = Path(
        snapshot_download(
            repo_id=args.model_id,
            revision=args.revision,
            local_files_only=args.local_files_only,
            allow_patterns=[
                "config.json",
                "pytorch_model.bin",
                "pytorch_model-*.bin",
                "pytorch_model.bin.index.json",
                "model.safetensors",
                "model-*.safetensors",
                "model.safetensors.index.json",
                "generation_config.json",
                "tokenizer_config.json",
                "special_tokens_map.json",
                "vocab.json",
                "sentencepiece.bpe.model",
                "README.md",
                "LICENSE",
                "LICENSE.txt",
            ],
        )
    )
    for name in TOKENIZER_FILES:
        source = snapshot / name
        if source.is_file():
            shutil.copy2(source, tokenizer_dir / name)
    if not (tokenizer_dir / "sentencepiece.bpe.model").is_file():
        raise RuntimeError("上游快照缺少 sentencepiece.bpe.model，无法构建 tokenizer。")
    if not (tokenizer_dir / "vocab.json").is_file():
        raise RuntimeError("上游快照缺少 vocab.json，无法构建 tokenizer。")

    converter = shutil.which("ct2-transformers-converter")
    if converter is None:
        raise RuntimeError(
            "找不到 ct2-transformers-converter，请安装 translation-convert extra"
        )
    subprocess.run(
        [
            converter,
            "--model",
            str(snapshot),
            "--output_dir",
            str(model_dir),
            "--quantization",
            "int8",
            "--force",
        ],
        check=True,
    )
    readme = snapshot / "README.md"
    if readme.is_file():
        shutil.copy2(readme, output / "UPSTREAM_MODEL_CARD.md")

    required_model_files = (model_dir / "model.bin", model_dir / "config.json")
    missing = [str(path.relative_to(output)) for path in required_model_files if not path.is_file()]
    if missing:
        raise RuntimeError("转换结果缺少必要文件：" + "、".join(missing))

    metadata = {
        "schema_version": 1,
        "model_id": package_id,
        "label": package_label,
        "upstream_model": args.model_id,
        "upstream_revision": args.revision,
        "runtime": "CTranslate2",
        "runtime_version": ctranslate2.__version__,
        "compute_type": "int8",
        "device": "cpu",
        "license": "MIT",
    }
    (output / "package.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    write_manifest(output)

    # A package is not considered built until it loads and translates with
    # network access explicitly disabled.
    verifier = ROOT / "scripts" / "verify_m2m100_package.py"
    subprocess.run(
        [sys.executable, str(verifier), "--package-dir", str(output)],
        cwd=ROOT,
        check=True,
    )
    archive_path = output.with_suffix(".zip")
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_STORED) as archive:
        for file_path in sorted(output.rglob("*")):
            if file_path.is_file():
                archive.write(file_path, file_path.relative_to(output).as_posix())

    print(
        json.dumps(
            {
                "status": "built_and_verified",
                "package": str(output),
                "archive": str(archive_path),
                "archive_size_bytes": archive_path.stat().st_size,
                "model_id": metadata["model_id"],
                "runtime": metadata["runtime"],
                "runtime_version": metadata["runtime_version"],
                "compute_type": metadata["compute_type"],
                "license": metadata["license"],
                "manifest": str(output / "files.sha256.json"),
            },
            ensure_ascii=False,
            indent=2,
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
