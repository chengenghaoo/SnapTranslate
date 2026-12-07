"""Build pinned OPUS-MT checkpoints as distributable CTranslate2 INT8 packages."""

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
REQUIRED_ASSETS = (
    "config.json", "pytorch_model.bin", "source.spm", "target.spm",
    "tokenizer_config.json", "vocab.json",
)
OPTIONAL_ASSETS = ("generation_config.json",)
LICENSE_URLS = {
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/legalcode.txt",
    "Apache-2.0": "https://www.apache.org/licenses/LICENSE-2.0.txt",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build one pinned OPUS-MT CTranslate2 package.")
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--license", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--source-prefix", default="")
    parser.add_argument("--output-root", type=Path, default=ROOT / "artifacts" / "translation-packages")
    parser.add_argument("--archive-url", default="")
    parser.add_argument("--local-files-only", action="store_true")
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_license(license_id: str, destination: Path) -> None:
    url = LICENSE_URLS.get(license_id)
    if url is None:
        raise ValueError(f"尚未配置许可证文本下载地址：{license_id}")
    request = urllib.request.Request(url, headers={"User-Agent": "SnapTranslate-model-packager/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        text = response.read().decode("utf-8")
    if len(text) < 1000:
        raise RuntimeError(f"下载到的许可证文本异常：{license_id}")
    destination.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    if len(args.revision) != 40 or any(ch not in "0123456789abcdef" for ch in args.revision):
        raise SystemExit("--revision 必须是 40 位小写十六进制 commit SHA")
    if args.license not in LICENSE_URLS:
        raise SystemExit("--license 目前只支持 CC-BY-4.0 或 Apache-2.0")
    try:
        import ctranslate2
        from huggingface_hub import snapshot_download
    except ImportError as exc:
        print('缺少转换依赖，请运行：py -m pip install -e ".[translation-convert]"', file=sys.stderr)
        print(exc, file=sys.stderr)
        return 2

    output_root = args.output_root.resolve()
    work = output_root / ".build" / args.source / args.target
    package = work / "package"
    tokenizer_dir = package / "tokenizer"
    if work.exists():
        shutil.rmtree(work)
    tokenizer_dir.mkdir(parents=True)
    print(f"准备固定版本模型：{args.model_id}@{args.revision}", flush=True)
    snapshot = Path(snapshot_download(
        repo_id=args.model_id, revision=args.revision,
        allow_patterns=[*REQUIRED_ASSETS, *OPTIONAL_ASSETS, "README.md"],
        local_files_only=args.local_files_only,
    ))
    missing = [name for name in REQUIRED_ASSETS if not (snapshot / name).is_file()]
    if missing:
        raise RuntimeError("上游模型缺少必需文件：" + ", ".join(missing))
    for name in (*REQUIRED_ASSETS, *OPTIONAL_ASSETS):
        source = snapshot / name
        if source.is_file():
            shutil.copy2(source, tokenizer_dir / name)
    readme = snapshot / "README.md"
    if readme.is_file():
        shutil.copy2(readme, package / "UPSTREAM_MODEL_CARD.md")

    converter = shutil.which("ct2-transformers-converter")
    if converter is None:
        raise RuntimeError("找不到 ct2-transformers-converter，请安装 translation-convert extra")
    subprocess.run([converter, "--model", str(snapshot), "--output_dir",
                    str(package / "model"), "--quantization", "int8", "--force"], check=True)

    model_id = f"opus-mt-{args.source}-{args.target}"
    download_license(args.license, package / f"LICENSE-{args.license}.txt")
    notice = (
        f"SnapTranslate third-party model notice\n\n"
        f"Model: {args.model_id}\n"
        f"Upstream revision: {args.revision}\n"
        f"Upstream project: Helsinki-NLP / OPUS-MT\n"
        f"Model source: https://huggingface.co/{args.model_id}/tree/{args.revision}\n"
        f"License: {args.license} ({LICENSE_URLS[args.license]})\n\n"
        "This package contains a converted and INT8-quantized CTranslate2 version "
        "of the upstream model. The upstream model card, when supplied, is included "
        "as UPSTREAM_MODEL_CARD.md. SnapTranslate does not claim ownership of the "
        "upstream model or its training data.\n"
    )
    (package / "NOTICE.txt").write_text(notice, encoding="utf-8")
    metadata = {
        "schema_version": 1, "model_id": model_id, "source": args.source,
        "target": args.target, "label": args.label, "upstream_model": args.model_id,
        "upstream_revision": args.revision, "license": args.license,
        "license_url": LICENSE_URLS[args.license],
        "source_prefix": args.source_prefix, "runtime": "CTranslate2",
        "runtime_version": ctranslate2.__version__, "compute_type": "int8", "device": "cpu",
    }
    (package / "package.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    output_root.mkdir(parents=True, exist_ok=True)
    archive_path = output_root / f"{args.source}-{args.target}.zip"
    if archive_path.exists():
        archive_path.unlink()
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(package.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(package).as_posix())
    digest = sha256_file(archive_path)
    size = archive_path.stat().st_size
    archive_path.with_suffix(".zip.sha256").write_text(
        f"{digest}  {archive_path.name}\n", encoding="ascii"
    )
    entry = {
        "model_id": model_id, "source": args.source, "target": args.target,
        "label": args.label, "upstream_model": args.model_id,
        "upstream_revision": args.revision, "license": args.license,
        "source_prefix": args.source_prefix, "archive_url": args.archive_url or None,
        "archive_sha256": digest, "archive_size": size,
    }
    print(json.dumps({"status": "success", "archive": str(archive_path),
                      "sha256": digest, "size_bytes": size,
                      "catalog_entry": entry}, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
