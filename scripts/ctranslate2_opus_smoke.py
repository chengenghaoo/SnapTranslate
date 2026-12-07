"""Download, convert, and run a CPU-only OPUS-MT zh→en CTranslate2 smoke test.

This is a developer proof-of-compatibility script. It does not change the app's
currently configured translation provider.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from time import perf_counter

MODEL_ID = "Helsinki-NLP/opus-mt-zh-en"
SAMPLE_TEXT = "你好，欢迎使用 SnapTranslate。这是一段完全离线的中文翻译测试。"
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "artifacts" / "ctranslate2" / "opus-mt-zh-en"
MODEL_FILES = [
    "config.json",
    "generation_config.json",
    "pytorch_model.bin",
    "source.spm",
    "target.spm",
    "tokenizer_config.json",
    "vocab.json",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert OPUS-MT zh-en to INT8 and run one CPU translation."
    )
    parser.add_argument("--model-id", default=MODEL_ID)
    parser.add_argument("--revision", default="main")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--text", default=SAMPLE_TEXT)
    parser.add_argument(
        "--local-files-only",
        action="store_true",
        help="Do not contact Hugging Face; use an already cached model snapshot.",
    )
    parser.add_argument("--intra-threads", type=int, default=6)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        import ctranslate2
        from huggingface_hub import snapshot_download
        from transformers import MarianTokenizer
    except ImportError as exc:
        print(
            '缺少验证依赖。请运行：py -m pip install -e ".[translation-convert]"',
            file=sys.stderr,
        )
        print(f"详细原因：{exc}", file=sys.stderr)
        return 2

    output_dir = args.output_dir.resolve()
    model_dir = output_dir / "model"
    tokenizer_dir = output_dir / "tokenizer"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"模型：{args.model_id}", flush=True)
    print("步骤 1/3：准备 Hugging Face 模型文件…", flush=True)
    snapshot = Path(
        snapshot_download(
            repo_id=args.model_id,
            revision=args.revision,
            allow_patterns=MODEL_FILES,
            local_files_only=args.local_files_only,
        )
    )
    tokenizer_dir.mkdir(parents=True, exist_ok=True)
    for filename in MODEL_FILES:
        source = snapshot / filename
        if source.is_file():
            shutil.copy2(source, tokenizer_dir / filename)

    required = ("config.json", "source.spm", "target.spm", "vocab.json")
    missing = [name for name in required if not (tokenizer_dir / name).is_file()]
    if missing:
        raise RuntimeError("模型快照缺少必要文件：" + ", ".join(missing))

    print("步骤 2/3：转换为 CTranslate2 INT8…", flush=True)
    converter = shutil.which("ct2-transformers-converter")
    if converter is None:
        raise RuntimeError(
            "找不到 ct2-transformers-converter。请确认安装了 "
            '.[translation-convert]，并在当前虚拟环境中运行。'
        )
    command = [
        converter,
        "--model", str(snapshot),
        "--output_dir", str(model_dir),
        "--quantization", "int8",
        "--force",
    ]
    subprocess.run(command, check=True)

    print("步骤 3/3：使用 CPU 执行翻译…", flush=True)
    tokenizer = MarianTokenizer.from_pretrained(tokenizer_dir, local_files_only=True)
    translator = ctranslate2.Translator(
        str(model_dir),
        device="cpu",
        compute_type="int8",
        intra_threads=max(1, args.intra_threads),
    )
    source_tokens = tokenizer.convert_ids_to_tokens(
        tokenizer.encode(args.text, add_special_tokens=True)
    )
    started = perf_counter()
    hypotheses = translator.translate_batch(
        [source_tokens],
        beam_size=4,
        max_decoding_length=256,
    )
    elapsed = perf_counter() - started
    translated_tokens = hypotheses[0].hypotheses[0]
    translated_ids = tokenizer.convert_tokens_to_ids(translated_tokens)
    translated_text = tokenizer.decode(translated_ids, skip_special_tokens=True).strip()

    if not translated_text:
        raise RuntimeError("CTranslate2 已执行，但返回了空译文。")

    result = {
        "status": "success",
        "provider": "CTranslate2",
        "ctranslate2_version": ctranslate2.__version__,
        "model_id": args.model_id,
        "requested_revision": args.revision,
        "resolved_snapshot": str(snapshot),
        "source": "zh",
        "target": "en",
        "device": "cpu",
        "compute_type": "int8",
        "original": args.text,
        "translated": translated_text,
        "translation_seconds": round(elapsed, 3),
        "model_directory": str(model_dir),
        "tokenizer_directory": str(tokenizer_dir),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
