"""Verify a real M2M100 package loads and translates with network access blocked."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

REQUIRED_FILES = (
    "model/model.bin",
    "model/config.json",
    "tokenizer/tokenizer_config.json",
    "tokenizer/vocab.json",
    "tokenizer/sentencepiece.bpe.model",
)
SMOKE_CASES = (
    ("zh", "en", "请在设置中选择需要安装的翻译语言包。"),
    ("en", "zh", "Please select the translation model you want to install in Settings."),
    ("zh", "ja", "安装离线模型后，即使电脑没有连接互联网，也可以继续使用翻译功能。"),
    ("ja", "zh", "この機能はインターネット接続なしで利用できます。"),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Offline load and translation smoke test for a real M2M100 package."
    )
    parser.add_argument(
        "--package-dir",
        type=Path,
        required=True,
        help="Built package directory containing model/, tokenizer/, and package.json.",
    )
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--beam-size", type=int, default=4)
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def block_network() -> None:
    def denied(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("Offline verification blocked an attempted network connection.")

    socket.socket.connect = denied  # type: ignore[method-assign]
    socket.create_connection = denied  # type: ignore[assignment]


def verify_manifest(package_dir: Path) -> int:
    manifest_path = package_dir / "files.sha256.json"
    if not manifest_path.is_file():
        raise RuntimeError("缺少 files.sha256.json，无法验证模型包文件完整性。")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not manifest:
        raise RuntimeError("模型包 SHA-256 清单为空或格式错误。")
    checked = 0
    for relative, expected in manifest.items():
        path = (package_dir / relative).resolve()
        if package_dir.resolve() not in path.parents or not path.is_file():
            raise RuntimeError(f"模型包文件缺失或路径异常：{relative}")
        actual = sha256_file(path)
        if actual != expected:
            raise RuntimeError(
                f"模型包文件校验失败：{relative}（期望 {expected}，实际 {actual}）"
            )
        checked += 1
    return checked


def main() -> int:
    args = parse_args()
    package_dir = args.package_dir.resolve()
    if not package_dir.is_dir():
        raise SystemExit(f"找不到模型包目录：{package_dir}")

    metadata_path = package_dir / "package.json"
    if not metadata_path.is_file():
        raise SystemExit("模型包缺少 package.json。")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if metadata.get("runtime") != "CTranslate2" or metadata.get("compute_type") != "int8":
        raise SystemExit("模型包运行时或量化类型不符合 CTranslate2 CPU INT8 要求。")
    if metadata.get("device") != "cpu":
        raise SystemExit("模型包 metadata 未声明 CPU 运行。")

    missing = [name for name in REQUIRED_FILES if not (package_dir / name).is_file()]
    if missing:
        raise SystemExit("模型包文件不完整：" + "、".join(missing))
    checked_files = verify_manifest(package_dir)

    # Set offline flags before importing Transformers/Hugging Face libraries.
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_DATASETS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    block_network()

    import ctranslate2
    from transformers import M2M100Tokenizer

    from snaptranslate.core.translation.m2m100_engine import M2M100TranslationEngine

    started = time.perf_counter()
    tokenizer = M2M100Tokenizer.from_pretrained(
        str(package_dir / "tokenizer"),
        local_files_only=True,
    )
    translator = ctranslate2.Translator(
        str(package_dir / "model"),
        device="cpu",
        compute_type="int8",
        intra_threads=max(1, args.threads),
    )
    load_seconds = time.perf_counter() - started
    print(
        f"[PASS] package integrity: {checked_files} files | "
        f"CTranslate2 {ctranslate2.__version__} | CPU INT8 | offline",
        flush=True,
    )
    print(f"[PASS] tokenizer + model load: {load_seconds:.2f}s", flush=True)

    # Exercise the same application adapter used by the desktop app.
    engine = M2M100TranslationEngine(
        package_dir,
        intra_threads=max(1, args.threads),
        beam_size=max(1, args.beam_size),
    )
    for source, target, text in SMOKE_CASES:
        started = time.perf_counter()
        translated = engine.translate(text, source, target)
        elapsed = time.perf_counter() - started
        if not translated.strip():
            raise RuntimeError(f"{source} → {target} 返回空译文。")
        print(
            f"[PASS] offline translation {source} → {target}: "
            f"{elapsed:.2f}s | {translated}",
            flush=True,
        )

    print(
        json.dumps(
            {
                "status": "offline_verified",
                "model_id": metadata.get("model_id"),
                "checked_files": checked_files,
                "load_seconds": round(load_seconds, 3),
                "translation_cases": len(SMOKE_CASES),
                "network_access": "blocked",
            },
            ensure_ascii=False,
            indent=2,
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
