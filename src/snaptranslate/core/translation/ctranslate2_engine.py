"""CPU INT8 translation adapter backed by local CTranslate2 OPUS-MT packages.

Expected package layout:
    <model_root>/<source>-<target>/
        model/       # CTranslate2-converted model
        tokenizer/   # local Marian tokenizer assets

This adapter does not download models and never performs an English pivot.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from snaptranslate.core.translation.engine import TranslationDirection
from snaptranslate.core.translation.language import detect_source_language


class CTranslate2TranslationEngine:
    """Lazy-loading CTranslate2 provider for installed direct OPUS-MT pairs."""

    def __init__(self, model_root: Path, intra_threads: int = 4) -> None:
        self.model_root = Path(model_root)
        self.intra_threads = max(1, int(intra_threads))
        self._loaded: dict[TranslationDirection, tuple[Any, Any]] = {}

    @staticmethod
    def _is_complete_package(package_dir: Path) -> bool:
        model_dir = package_dir / "model"
        tokenizer_dir = package_dir / "tokenizer"
        return (
            (model_dir / "config.json").is_file()
            and (tokenizer_dir / "tokenizer_config.json").is_file()
            and (tokenizer_dir / "vocab.json").is_file()
            and (tokenizer_dir / "source.spm").is_file()
            and (tokenizer_dir / "target.spm").is_file()
        )

    def available_directions(self) -> set[TranslationDirection]:
        """Discover complete local packages without importing the runtime."""
        if not self.model_root.is_dir():
            return set()

        directions: set[TranslationDirection] = set()
        for package_dir in self.model_root.iterdir():
            if not package_dir.is_dir() or not self._is_complete_package(package_dir):
                continue
            parts = package_dir.name.split("-")
            if len(parts) == 2 and all(parts):
                directions.add((parts[0], parts[1]))
        return directions

    def _load_direction(self, source: str, target: str) -> tuple[Any, Any]:
        direction = (source, target)
        cached = self._loaded.get(direction)
        if cached is not None:
            return cached

        package_dir = self.model_root / f"{source}-{target}"
        if not self._is_complete_package(package_dir):
            raise RuntimeError(
                f"尚未安装 {source} → {target} 的 CTranslate2 直译模型。"
                "请先在模型管理中下载并安装该方向；翻译时不会自动联网下载或通过英语中转。"
            )

        try:
            import ctranslate2
            from transformers import MarianTokenizer
        except ImportError as exc:
            raise RuntimeError(
                "CTranslate2 翻译组件未安装。开发环境请运行："
                'py -m pip install -e ".[translation-ctranslate2]"'
            ) from exc

        try:
            tokenizer = MarianTokenizer.from_pretrained(
                package_dir / "tokenizer",
                local_files_only=True,
            )
            translator = ctranslate2.Translator(
                str(package_dir / "model"),
                device="cpu",
                compute_type="int8",
                intra_threads=self.intra_threads,
            )
        except Exception as exc:
            raise RuntimeError(
                f"无法加载 {source} → {target} 本地翻译模型，请检查模型文件是否完整。"
            ) from exc

        loaded = (translator, tokenizer)
        self._loaded[direction] = loaded
        return loaded

    def translate(self, text: str, source: str, target: str) -> str:
        """Translate with a lazily loaded CPU INT8 model for one direct pair."""
        content = text.strip()
        if not content:
            return ""
        if source == "auto":
            source = detect_source_language(content)
        if source == target:
            return content

        translator, tokenizer = self._load_direction(source, target)
        try:
            input_ids = tokenizer.encode(content, add_special_tokens=True)
            source_tokens = tokenizer.convert_ids_to_tokens(input_ids)
            results = translator.translate_batch(
                [source_tokens],
                beam_size=4,
                max_decoding_length=256,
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
