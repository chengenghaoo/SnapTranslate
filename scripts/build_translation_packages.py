"""Build pinned OPUS-MT checkpoints as distributable CTranslate2 INT8 packages."""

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
ASSETS = ("config.json", "generation_config.json", "pytorch_model.bin",
          "source.spm", "target.spm", "tokenizer_config.json", "vocab.json")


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


def main() -> int:
    args = parse_args()
    if len(args.revision) != 40 or any(ch not in "0123456789abcdef" for ch in args.revision):
        raise SystemExit("--revision 必须是 40 位小写十六进制 commit SHA")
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
        allow_patterns=list(ASSETS), local_files_only=args.local_files_only,
    ))
    missing = [name for name in ASSETS if not (snapshot / name).is_file()]
    if missing:
        raise RuntimeError("上游模型缺少文件：" + ", ".join(missing))
    for name in ASSETS:
        shutil.copy2(snapshot / name, tokenizer_dir / name)

    converter = shutil.which("ct2-transformers-converter")
    if converter is None:
        raise RuntimeError("找不到 ct2-transformers-converter，请安装 translation-convert extra")
    subprocess.run([converter, "--model", str(snapshot), "--output_dir",
                    str(package / "model"), "--quantization", "int8", "--force"], check=True)

    model_id = f"opus-mt-{args.source}-{args.target}"
    metadata = {
        "schema_version": 1, "model_id": model_id, "source": args.source,
        "target": args.target, "label": args.label, "upstream_model": args.model_id,
        "upstream_revision": args.revision, "license": args.license,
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
