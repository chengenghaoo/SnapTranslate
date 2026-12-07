"""Build a pinned M2M100 418M CTranslate2 INT8 package for local evaluation."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_ID = "facebook/m2m100_418M"
REVISION = "55c2e61bbf05dfb8d7abccdc3fae6fc8512fd636"
LICENSE_URL = "https://raw.githubusercontent.com/spdx/license-list-data/main/text/MIT.txt"
SOURCE_FILES = (
    "config.json",
    "pytorch_model.bin",
    "sentencepiece.bpe.model",
    "special_tokens_map.json",
    "tokenizer_config.json",
    "vocab.json",
)
OPTIONAL_FILES = ("generation_config.json", "README.md")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build the pinned M2M100 418M model as a CPU INT8 CTranslate2 package."
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=ROOT / "artifacts" / "m2m100-evaluation",
    )
    parser.add_argument("--revision", default=REVISION)
    parser.add_argument("--local-files-only", action="store_true")
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_mit_license(destination: Path) -> None:
    request = urllib.request.Request(
        LICENSE_URL, headers={"User-Agent": "SnapTranslate-model-evaluation/1.0"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        license_text = response.read().decode("utf-8")
    if "Permission is hereby granted, free of charge" not in license_text:
        raise RuntimeError("下载到的 MIT License 文本异常。")
    destination.write_text(license_text.rstrip() + "\n", encoding="utf-8")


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

    output_root = args.output_root.resolve()
    work_root = output_root / ".build"
    snapshot_dir = work_root / "upstream"
    package_dir = output_root / "package"
    model_dir = package_dir / "model"
    tokenizer_dir = package_dir / "tokenizer"

    if package_dir.exists():
        shutil.rmtree(package_dir)
    tokenizer_dir.mkdir(parents=True, exist_ok=True)

    print(
        f"下载固定版本：{MODEL_ID}@{args.revision}\n"
        "注意：上游 PyTorch 权重约 1.94 GB；只下载转换所需文件。",
        flush=True,
    )
    snapshot = Path(
        snapshot_download(
            repo_id=MODEL_ID,
            revision=args.revision,
            allow_patterns=[*SOURCE_FILES, *OPTIONAL_FILES],
            local_files_only=args.local_files_only,
            cache_dir=str(work_root / "hf-cache"),
        )
    )
    missing = [name for name in SOURCE_FILES if not (snapshot / name).is_file()]
    if missing:
        raise RuntimeError("上游模型缺少必需文件：" + ", ".join(missing))

    for name in (*SOURCE_FILES, *OPTIONAL_FILES):
        source = snapshot / name
        if source.is_file() and name != "pytorch_model.bin":
            shutil.copy2(source, tokenizer_dir / name)

    print("开始转换为 CTranslate2 INT8（CPU）……", flush=True)
    converter = shutil.which("ct2-transformers-converter")
    if converter is None:
        raise RuntimeError(
            "找不到 ct2-transformers-converter，请安装 translation-convert extra。"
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

    download_mit_license(package_dir / "LICENSE-MIT.txt")
    readme = snapshot / "README.md"
    if readme.is_file():
        shutil.copy2(readme, package_dir / "UPSTREAM_MODEL_CARD.md")

    metadata = {
        "schema_version": 1,
        "model_id": "m2m100-418m",
        "upstream_model": MODEL_ID,
        "upstream_revision": args.revision,
        "license": "MIT",
        "license_url": "https://opensource.org/license/mit/",
        "runtime": "CTranslate2",
        "runtime_version": ctranslate2.__version__,
        "compute_type": "int8",
        "device": "cpu",
        "supported_languages": 100,
        "package_purpose": "local-evaluation",
    }
    (package_dir / "package.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    notice = (
        "SnapTranslate third-party model evaluation notice\n\n"
        f"Model: {MODEL_ID}\n"
        f"Upstream revision: {args.revision}\n"
        "Upstream project: Meta AI / M2M-100\n"
        "Model source: https://huggingface.co/facebook/m2m100_418M\n"
        "License: MIT; see LICENSE-MIT.txt\n\n"
        "The upstream model is converted to CTranslate2 and INT8-quantized for "
        "CPU inference. The upstream model card is included when available. "
        "SnapTranslate does not claim ownership of the upstream model or its "
        "training data. This artifact is for local evaluation, not yet a release."
    )
    (package_dir / "NOTICE.txt").write_text(notice + "\n", encoding="utf-8")

    archive_path = output_root / "m2m100-418m-int8-test.zip"
    if archive_path.exists():
        archive_path.unlink()
    with zipfile.ZipFile(
        archive_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6
    ) as archive:
        for path in sorted(package_dir.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(package_dir).as_posix())

    digest = sha256_file(archive_path)
    size = archive_path.stat().st_size
    archive_path.with_suffix(".zip.sha256").write_text(
        f"{digest}  {archive_path.name}\n", encoding="ascii"
    )
    print(
        json.dumps(
            {
                "status": "success",
                "model": MODEL_ID,
                "revision": args.revision,
                "archive": str(archive_path),
                "sha256": digest,
                "size_bytes": size,
                "size_mib": round(size / (1024 * 1024), 2),
                "model_directory": str(model_dir),
                "tokenizer_directory": str(tokenizer_dir),
            },
            ensure_ascii=False,
            indent=2,
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
