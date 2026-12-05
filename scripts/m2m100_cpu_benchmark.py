"""Run a local CPU smoke test and benchmark for a converted M2M100 package."""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any


TEST_CASES = (
    # Chinese -> English
    {"id": "zh-en-01", "source": "zh", "target": "en", "text": "请在设置中选择需要安装的翻译语言包。", "reference": "Please select the translation language packages you need to install in Settings."},
    {"id": "zh-en-02", "source": "zh", "target": "en", "text": "截图内容只在本地处理，不会上传到服务器。", "reference": "Screenshot content is processed locally only and is not uploaded to a server."},
    {"id": "zh-en-03", "source": "zh", "target": "en", "text": "如果下载中断，请重新尝试，已经下载的文件不需要重复下载。", "reference": "If the download is interrupted, try again. Files that have already been downloaded do not need to be downloaded again."},
    # English -> Chinese
    {"id": "en-zh-01", "source": "en", "target": "zh", "text": "Please select the translation language pack you want to install in Settings.", "reference": "请在设置中选择你想安装的翻译语言包。"},
    {"id": "en-zh-02", "source": "en", "target": "zh", "text": "Your translation models are stored on this device.", "reference": "你的翻译模型存储在这台设备上。"},
    {"id": "en-zh-03", "source": "en", "target": "zh", "text": "Please select a source language before continuing.", "reference": "请先选择源语言，然后继续。"},
    # Chinese -> Japanese
    {"id": "zh-ja-01", "source": "zh", "target": "ja", "text": "欢迎使用 SnapTranslate，我们正在测试离线多语言翻译。", "reference": "SnapTranslateへようこそ。オフライン多言語翻訳をテストしています。"},
    {"id": "zh-ja-02", "source": "zh", "target": "ja", "text": "请先保存设置，然后重新启动软件。", "reference": "設定を保存してから、ソフトウェアを再起動してください。"},
    {"id": "zh-ja-03", "source": "zh", "target": "ja", "text": "这张图片中的文字无法识别。", "reference": "この画像内の文字を認識できません。"},
    # Japanese -> Chinese
    {"id": "ja-zh-01", "source": "ja", "target": "zh", "text": "SnapTranslateへようこそ。オフライン多言語翻訳をテストしています。", "reference": "欢迎使用 SnapTranslate。我们正在测试离线多语言翻译。"},
    {"id": "ja-zh-02", "source": "ja", "target": "zh", "text": "設定を変更するには、右上のボタンを押してください。", "reference": "要更改设置，请按右上角的按钮。"},
    {"id": "ja-zh-03", "source": "ja", "target": "zh", "text": "この機能はインターネット接続なしで利用できます。", "reference": "此功能无需连接互联网即可使用。"},
    # English -> Japanese
    {"id": "en-ja-01", "source": "en", "target": "ja", "text": "The model is downloaded once and can translate offline.", "reference": "モデルは一度ダウンロードすれば、オフラインで翻訳できます。"},
    {"id": "en-ja-02", "source": "en", "target": "ja", "text": "Choose only the languages you actually need.", "reference": "必要な言語だけを選択してください。"},
    {"id": "en-ja-03", "source": "en", "target": "ja", "text": "Your files remain on your computer.", "reference": "ファイルはお使いのコンピューター内に保存されます。"},
    # Japanese -> English
    {"id": "ja-en-01", "source": "ja", "target": "en", "text": "このモデルは一度ダウンロードすれば、オフラインで翻訳できます。", "reference": "Once this model is downloaded, it can translate offline."},
    {"id": "ja-en-02", "source": "ja", "target": "en", "text": "翻訳モデルをインストールすると、オフラインで使用できます。", "reference": "After installing the translation model, you can use it offline."},
    {"id": "ja-en-03", "source": "ja", "target": "en", "text": "このアプリは画像内の文字を認識して翻訳します。", "reference": "This app recognizes and translates text in images."},
)

FOCUSED_TEST_CASES = (
    # Chinese -> Japanese: offline/online distinction, negation, and instructions.
    {
        "id": "focus-zh-ja-01",
        "source": "zh",
        "target": "ja",
        "text": "安装离线模型后，即使电脑没有连接互联网，也可以继续使用翻译功能。",
        "reference": "オフラインモデルをインストールすれば、パソコンがインターネットに接続されていなくても、翻訳機能を引き続き使用できます。",
    },
    {
        "id": "focus-zh-ja-02",
        "source": "zh",
        "target": "ja",
        "text": "这不是在线翻译服务，输入的文本不会发送到外部服务器。",
        "reference": "これはオンライン翻訳サービスではありません。入力されたテキストは外部サーバーに送信されません。",
    },
    {
        "id": "focus-zh-ja-03",
        "source": "zh",
        "target": "ja",
        "text": "请先保存设置，不要立即关闭软件。",
        "reference": "先に設定を保存してください。ソフトウェアをすぐに閉じないでください。",
    },
    # Japanese -> Chinese: same semantic checks in the reverse direction.
    {
        "id": "focus-ja-zh-01",
        "source": "ja",
        "target": "zh",
        "text": "オフラインモデルをインストールすれば、パソコンがインターネットに接続されていなくても、翻訳機能を引き続き使用できます。",
        "reference": "安装离线模型后，即使电脑没有连接互联网，也可以继续使用翻译功能。",
    },
    {
        "id": "focus-ja-zh-02",
        "source": "ja",
        "target": "zh",
        "text": "これはオンライン翻訳サービスではありません。入力されたテキストは外部サーバーに送信されません。",
        "reference": "这不是在线翻译服务，输入的文本不会发送到外部服务器。",
    },
    {
        "id": "focus-ja-zh-03",
        "source": "ja",
        "target": "zh",
        "text": "先に設定を保存してください。ソフトウェアをすぐに閉じないでください。",
        "reference": "请先保存设置，不要立即关闭软件。",
    },
)


# Broad language-coverage smoke test: 40 non-English languages, each tested
# in both directions against English (80 cases total). These short, common
# phrases check language routing and basic output quality; they are not a
# substitute for a human-reviewed translation benchmark.
LANGUAGE_PHRASES = (
    ("af", "Hallo, dankie vir jou hulp."),
    ("am", "ሰላም፣ ስለ እርዳታዎ አመሰግናለሁ።"),
    ("ar", "مرحبًا، شكرًا على مساعدتك."),
    ("bg", "Здравейте, благодаря за помощта."),
    ("bn", "হ্যালো, আপনার সাহায্যের জন্য ধন্যবাদ।"),
    ("ca", "Hola, gràcies per la teva ajuda."),
    ("cs", "Dobrý den, děkuji za vaši pomoc."),
    ("da", "Hej, tak for din hjælp."),
    ("de", "Hallo, vielen Dank für deine Hilfe."),
    ("el", "Γεια σας, ευχαριστώ για τη βοήθειά σας."),
    ("es", "Hola, gracias por tu ayuda."),
    ("et", "Tere, aitäh abi eest."),
    ("fa", "سلام، از کمک شما متشکرم."),
    ("fi", "Hei, kiitos avustasi."),
    ("fr", "Bonjour, merci pour votre aide."),
    ("he", "שלום, תודה על העזרה שלך."),
    ("hi", "नमस्ते, आपकी मदद के लिए धन्यवाद।"),
    ("hr", "Pozdrav, hvala na pomoći."),
    ("hu", "Helló, köszönöm a segítségedet."),
    ("id", "Halo, terima kasih atas bantuan Anda."),
    ("it", "Ciao, grazie per il tuo aiuto."),
    ("ja", "こんにちは、ご協力ありがとうございます。"),
    ("km", "សួស្តី សូមអរគុណចំពោះជំនួយរបស់អ្នក។"),
    ("ko", "안녕하세요, 도와주셔서 감사합니다."),
    ("lt", "Sveiki, ačiū už jūsų pagalbą."),
    ("lv", "Sveiki, paldies par jūsu palīdzību."),
    ("ms", "Helo, terima kasih atas bantuan anda."),
    ("nl", "Hallo, bedankt voor je hulp."),
    ("no", "Hei, takk for hjelpen."),
    ("pl", "Cześć, dziękuję za pomoc."),
    ("pt", "Olá, obrigado pela sua ajuda."),
    ("ro", "Bună, mulțumesc pentru ajutor."),
    ("ru", "Здравствуйте, спасибо за вашу помощь."),
    ("sw", "Habari, asante kwa msaada wako."),
    ("th", "สวัสดี ขอบคุณสำหรับความช่วยเหลือของคุณ"),
    ("tr", "Merhaba, yardımınız için teşekkür ederim."),
    ("uk", "Вітаю, дякую за вашу допомогу."),
    ("ur", "السلام علیکم، آپ کی مدد کا شکریہ۔"),
    ("vi", "Xin chào, cảm ơn bạn đã giúp đỡ."),
    ("zh", "你好，感谢你的帮助。"),
)

WIDE_LANGUAGE_TEST_CASES = tuple(
    case
    for language, localized_phrase in LANGUAGE_PHRASES
    for case in (
        {
            "id": f"en-{language}",
            "source": "en",
            "target": language,
            "text": "Hello, thank you for your help.",
            "reference": localized_phrase,
        },
        {
            "id": f"{language}-en",
            "source": language,
            "target": "en",
            "text": localized_phrase,
            "reference": "Hello, thank you for your help.",
        },
    )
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
    parser.add_argument(
        "--focus",
        action="store_true",
        help="只运行针对中文↔日文的离线/在线、否定句和指令语气测试（6 条）。",
    )
    parser.add_argument(
        "--wide-languages",
        action="store_true",
        help="运行 40 种非英语语言与英语的双向覆盖测试（共 80 条）。",
    )
    parser.add_argument("--output", type=Path, default=None)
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
    missing_language_codes = [
        code for code, _ in LANGUAGE_PHRASES
        if code not in tokenizer.lang_code_to_token
    ]
    if missing_language_codes:
        raise SystemExit(
            "当前 tokenizer 缺少以下语言代码，无法执行 40 语言测试："
            + ", ".join(missing_language_codes)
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

    if args.focus and args.wide_languages:
        raise SystemExit("请勿同时使用 --focus 和 --wide-languages")
    if args.focus:
        selected_cases = FOCUSED_TEST_CASES
        test_suite = "focused-zh-ja"
        default_output = "artifacts/m2m100-evaluation/m2m100-focused-benchmark.json"
    elif args.wide_languages:
        selected_cases = WIDE_LANGUAGE_TEST_CASES
        test_suite = "wide-40-languages"
        default_output = "artifacts/m2m100-evaluation/m2m100-40-language-benchmark.json"
    else:
        selected_cases = TEST_CASES
        test_suite = "general-18"
        default_output = "artifacts/m2m100-evaluation/benchmark.json"
    output_path = args.output or Path(default_output)
    results: list[dict[str, Any]] = []
    for case in selected_cases:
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
            f"  参考：{case['reference']}\n"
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
        "test_suite": test_suite,
        "language_count": 40 if args.wide_languages else None,
        "translation_case_count": len(results),
        "languages": [code for code, _ in LANGUAGE_PHRASES] if args.wide_languages else None,
        "load_seconds": round(load_seconds, 3),
        "warmup_seconds": round(warmup_seconds, 3),
        "working_set_mb_after_tests": windows_working_set_mb(),
        "cases": results,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"\n测试报告：{output_path.resolve()}", flush=True)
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
