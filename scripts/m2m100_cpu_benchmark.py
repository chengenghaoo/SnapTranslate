"""Run a local CPU smoke test and benchmark for a converted M2M100 package."""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any


TEST_CASES = (
    {
        "id": "zh-en",
        "source": "zh",
        "target": "en",
        "text": "请在设置中选择需要安装的翻译语言包。",
    },
    {
        "id": "en-zh",
        "source": "en",
        "target": "zh",
        "text": "Please select the translation language pack you want to install in Settings.",
    },
    {
        "id": "zh-ja",
        "source": "zh",
        "target": "ja",
        "text": "欢迎使用 SnapTranslate，我们正在测试离线多语言翻译。",
    },
    {
        "id": "ja-zh",
        "source": "ja",
        "target": "zh",
        "text": "SnapTranslateへようこそ。オフライン多言語翻訳をテストしています。",
    },
    {
        "id": "en-ja",
        "source": "en",
        "target": "ja",
        "text": "The model is downloaded once and can translate offline.",
    },
    {
        "id": "ja-en",
        "source": "ja",
        "target": "en",
        "text": "このモデルは一度ダウンロードすれば、オフラインで翻訳できます。",
    },
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Benchmark M2M100 418M CTranslate2 INT8 on CPU."
    )
    parser.add_argument(
        "--package-dir",
        type=Path,
        default=Path("artifacts/m2m100-evaluation/package"),
    )
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--beam-size", type=int, default=4)
    parser.add_argument("--output", type=Path, default=Path("artifacts/m2m100-evaluation/benchmark.json"))
    return parser.parse_args()


def windows_working_set_mb() -> float | None:
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        process = ctypes.windll.kernel32.GetCurrentProcess()
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(
            process, ctypes.byref(counters), counters.cb
        )
        if not ok:
            return None
        return round(counters.WorkingSetSize / (1024 * 1024), 1)
    except Exception:
        return None


def translate_one(
    translator: Any,
    tokenizer: Any,
    text: str,
    source: str,
    target: str,
    beam_size: int,
) -> str:
    tokenizer.src_lang = source
    encoded_ids = tokenizer.encode(text)
    source_tokens = tokenizer.convert_ids_to_tokens(encoded_ids)
    target_prefix = [tokenizer.lang_code_to_token[target]]
    results = translator.translate_batch(
        [source_tokens],
        target_prefix=[target_prefix],
        beam_size=beam_size,
        max_decoding_length=256,
    )
    if not results or not results[0].hypotheses:
        raise RuntimeError(f"{source}->{target} 没有返回翻译结果")
    # M2M100 returns the forced target-language token at hypothesis position 0.
    output_tokens = results[0].hypotheses[0][1:]
    output_ids = tokenizer.convert_tokens_to_ids(output_tokens)
    return tokenizer.decode(output_ids, skip_special_tokens=True).strip()


def main() -> int:
    args = parse_args()
    package_dir = args.package_dir.resolve()
    model_dir = package_dir / "model"
    tokenizer_dir = package_dir / "tokenizer"
    if not (model_dir / "model.bin").is_file():
        raise SystemExit(f"找不到 CTranslate2 模型文件：{model_dir / 'model.bin'}")
    if not (tokenizer_dir / "sentencepiece.bpe.model").is_file():
        raise SystemExit(f"找不到 SentencePiece 文件：{tokenizer_dir}")

    try:
        import ctranslate2
        from transformers import M2M100Tokenizer
    except ImportError as exc:
        raise SystemExit(
            '缺少运行依赖，请运行：py -m pip install -e ".[translation-ctranslate2]"'
        ) from exc

    thread_count = max(1, args.threads)
    print(
        f"CTranslate2 {ctranslate2.__version__} | CPU | INT8 | threads={thread_count}",
        flush=True,
    )
    started = time.perf_counter()
    tokenizer = M2M100Tokenizer.from_pretrained(
        str(tokenizer_dir), local_files_only=True
    )
    translator = ctranslate2.Translator(
        str(model_dir),
        device="cpu",
        compute_type="int8",
        intra_threads=thread_count,
    )
    load_seconds = time.perf_counter() - started
    print(f"模型加载完成：{load_seconds:.2f}s", flush=True)

    # Warm-up is measured separately and excluded from per-case timings.
    warmup_started = time.perf_counter()
    translate_one(
        translator, tokenizer, "Hello world.", "en", "zh", args.beam_size
    )
    warmup_seconds = time.perf_counter() - warmup_started

    results: list[dict[str, Any]] = []
    for case in TEST_CASES:
        started = time.perf_counter()
        output = translate_one(
            translator,
            tokenizer,
            case["text"],
            case["source"],
            case["target"],
            args.beam_size,
        )
        elapsed = time.perf_counter() - started
        item = {
            **case,
            "translation": output,
            "seconds": round(elapsed, 3),
        }
        results.append(item)
        print(
            f"[{case['id']}] {elapsed:.3f}s\n"
            f"  原文：{case['text']}\n"
            f"  译文：{output}",
            flush=True,
        )

    report = {
        "status": "success",
        "provider": "CTranslate2",
        "model": "facebook/m2m100_418M",
        "device": "cpu",
        "compute_type": "int8",
        "threads": thread_count,
        "load_seconds": round(load_seconds, 3),
        "warmup_seconds": round(warmup_seconds, 3),
        "working_set_mb_after_tests": windows_working_set_mb(),
        "cases": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"\n测试报告：{args.output.resolve()}", flush=True)
    print(
        "当前进程工作集："
        + (
            f"{report['working_set_mb_after_tests']} MB"
            if report["working_set_mb_after_tests"] is not None
            else "未能自动读取（可用任务管理器查看）"
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
