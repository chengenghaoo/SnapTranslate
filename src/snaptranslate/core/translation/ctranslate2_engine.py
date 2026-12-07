"""CPU INT8 translation adapter backed by local CTranslate2 OPUS-MT packages."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from snaptranslate.core.translation.engine import TranslationDirection
from snaptranslate.core.translation.language import detect_source_language


class CTranslate2TranslationEngine:
    """Lazy-loading CPU INT8 provider; direct directions only, never English pivot."""

    def __init__(self, model_root: Path, intra_threads: int = 4) -> None:
        self.model_root = Path(model_root)
        self.intra_threads = max(1, int(intra_threads))
        self._loaded: dict[TranslationDirection, tuple[Any, Any, str]] = {}

    @staticmethod
    def _is_complete_package(package_dir: Path) -> bool:
        model = package_dir / "model"
        tokenizer = package_dir / "tokenizer"
        return (
            (model / "config.json").is_file()
            and all((tokenizer / name).is_file() for name in (
                "tokenizer_config.json", "vocab.json", "source.spm", "target.spm"
            ))
            and (package_dir / "package.json").is_file()
        )

    def available_directions(self) -> set[TranslationDirection]:
        if not self.model_root.is_dir():
            return set()
        directions = set()
        for path in self.model_root.iterdir():
            if path.is_dir() and self._is_complete_package(path):
                parts = path.name.split("-")
                if len(parts) == 2 and all(parts):
                    directions.add((parts[0], parts[1]))
        return directions

    def _load_direction(self, source: str, target: str) -> tuple[Any, Any, str]:
        direction = (source, target)
        if direction in self._loaded:
            return self._loaded[direction]
        package = self.model_root / f"{source}-{target}"
        if not self._is_complete_package(package):
            raise RuntimeError(
                f"尚未安装 {source} → {target} 的 CTranslate2 直译模型。"
                "请先在模型管理中下载并安装该方向；翻译时不会自动联网下载或通过英语中转。"
            )
        try:
            import ctranslate2
            from transformers import MarianTokenizer
            metadata = json.loads((package / "package.json").read_text(encoding="utf-8"))
            prefix = str(metadata.get("source_prefix", "")).strip()
            tokenizer = MarianTokenizer.from_pretrained(package / "tokenizer", local_files_only=True)
            translator = ctranslate2.Translator(
                str(package / "model"), device="cpu", compute_type="int8",
                intra_threads=self.intra_threads,
            )
        except ImportError as exc:
            raise RuntimeError(
                "CTranslate2 翻译组件未安装。开发环境请运行："
                'py -m pip install -e ".[translation-ctranslate2]"'
            ) from exc
        except Exception as exc:
            raise RuntimeError(f"无法加载 {source} → {target} 本地翻译模型，请检查模型文件。") from exc
        loaded = (translator, tokenizer, prefix)
        self._loaded[direction] = loaded
        return loaded

    def translate(self, text: str, source: str, target: str) -> str:
        content = text.strip()
        if not content:
            return ""
        if source == "auto":
            source = detect_source_language(content)
        if source == target:
            return content
        translator, tokenizer, prefix = self._load_direction(source, target)
        try:
            model_input = f"{prefix} {content}".strip() if prefix else content
            input_ids = tokenizer.encode(model_input, add_special_tokens=True)
            source_tokens = tokenizer.convert_ids_to_tokens(input_ids)
            results = translator.translate_batch(
                [source_tokens], beam_size=4, max_decoding_length=256
            )
            if not results or not results[0].hypotheses:
                raise RuntimeError("模型没有返回翻译结果。")
            output_ids = tokenizer.convert_tokens_to_ids(results[0].hypotheses[0])
            translated = tokenizer.decode(output_ids, skip_special_tokens=True).strip()
        except Exception as exc:
            if isinstance(exc, RuntimeError) and str(exc) == "模型没有返回翻译结果。":
                raise
            raise RuntimeError(f"{source} → {target} 翻译失败：{exc}") from exc
        if not translated:
            raise RuntimeError("CTranslate2 已执行，但返回了空译文。")
        return translated
