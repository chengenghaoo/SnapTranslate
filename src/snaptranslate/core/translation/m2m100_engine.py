"""CPU INT8 translation adapter for a local CTranslate2 M2M100 package."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from snaptranslate.core.translation.engine import TranslationDirection
from snaptranslate.core.translation.language import detect_source_language


class M2M100TranslationEngine:
    """Lazy-loading multilingual M2M100 engine; never downloads or pivots."""

    def __init__(self, package_dir: Path, intra_threads: int = 4, beam_size: int = 4) -> None:
        self.package_dir = Path(package_dir)
        self.model_dir = self.package_dir / "model"
        self.tokenizer_dir = self.package_dir / "tokenizer"
        self.intra_threads = max(1, int(intra_threads))
        self.beam_size = max(1, int(beam_size))
        self._translator: Any | None = None
        self._tokenizer: Any | None = None
        self._supported_languages: set[str] = set()

    def _load(self) -> None:
        if self._translator is not None and self._tokenizer is not None:
            return
        if not (self.model_dir / "model.bin").is_file():
            raise RuntimeError("M2M100 模型文件不完整：找不到 model/model.bin。")
        if not (self.tokenizer_dir / "sentencepiece.bpe.model").is_file():
            raise RuntimeError("M2M100 tokenizer 不完整：找不到 sentencepiece.bpe.model。")
        try:
            import ctranslate2
            from transformers import M2M100Tokenizer

            tokenizer = M2M100Tokenizer.from_pretrained(
                str(self.tokenizer_dir), local_files_only=True
            )
            translator = ctranslate2.Translator(
                str(self.model_dir),
                device="cpu",
                compute_type="int8",
                intra_threads=self.intra_threads,
            )
        except ImportError as exc:
            raise RuntimeError(
                '缺少 M2M100 推理依赖，请运行：py -m pip install -e ".[translation-ctranslate2]"'
            ) from exc
        except Exception as exc:
            raise RuntimeError(f"无法加载本地 M2M100 模型：{exc}") from exc
        self._tokenizer = tokenizer
        self._translator = translator
        self._supported_languages = set(tokenizer.lang_code_to_token)

    def initialize(self) -> None:
        """Load the local tokenizer and CPU INT8 model without translating text."""
        self._load()

    def available_directions(self) -> set[TranslationDirection]:
        self._load()
        return {
            (source, target)
            for source in self._supported_languages
            for target in self._supported_languages
            if source != target
        }

    def translate(self, text: str, source: str, target: str) -> str:
        content = text.strip()
        if not content:
            return ""
        if source == "auto":
            source = detect_source_language(content)
        if source == target:
            return content
        self._load()
        if source not in self._supported_languages or target not in self._supported_languages:
            raise ValueError(f"M2M100 不支持语言方向：{source} → {target}")
        assert self._tokenizer is not None and self._translator is not None
        try:
            self._tokenizer.src_lang = source
            input_ids = self._tokenizer.encode(content)
            source_tokens = self._tokenizer.convert_ids_to_tokens(input_ids)
            target_prefix = [self._tokenizer.lang_code_to_token[target]]
            results = self._translator.translate_batch(
                [source_tokens],
                target_prefix=[target_prefix],
                beam_size=self.beam_size,
                max_decoding_length=512,
            )
            if not results or not results[0].hypotheses:
                raise RuntimeError("模型没有返回翻译结果。")
            output_tokens = results[0].hypotheses[0][1:]
            output_ids = self._tokenizer.convert_tokens_to_ids(output_tokens)
            translated = self._tokenizer.decode(
                output_ids, skip_special_tokens=True
            ).strip()
        except Exception as exc:
            if isinstance(exc, RuntimeError) and str(exc) == "模型没有返回翻译结果。":
                raise
            raise RuntimeError(f"{source} → {target} 翻译失败：{exc}") from exc
        if not translated:
            raise RuntimeError("M2M100 已执行，但返回了空译文。")
        return translated
