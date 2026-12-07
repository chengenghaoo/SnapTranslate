"""Select an installed offline translation package by stable model ID."""

from __future__ import annotations

from pathlib import Path

from snaptranslate.core.translation.ctranslate2_engine import CTranslate2TranslationEngine
from snaptranslate.core.translation.engine import TranslationDirection
from snaptranslate.core.translation.language import M2M100_LANGUAGE_NAMES, detect_source_language
from snaptranslate.core.translation.m2m100_engine import M2M100TranslationEngine
from snaptranslate.core.translation.translation_model_manager import TranslationModelManager


class ModelBasedTranslationEngine:
    """Route translation requests to the selected, already-installed local model."""

    def __init__(
        self,
        model_root: Path,
        catalog_path: Path,
        default_model_id: str = "m2m100-418m-int8",
    ) -> None:
        self.model_root = Path(model_root)
        self.manager = TranslationModelManager(self.model_root, Path(catalog_path))
        self._specs = {spec.model_id: spec for spec in self.manager.list_models()}
        self._selected_model_id = (
            default_model_id
            if default_model_id in self._specs
            else next(iter(self._specs), "")
        )
        self._engine = None
        self._engine_model_id = ""
        self._validation_cache: dict[str, tuple[tuple, bool]] = {}

    @property
    def selected_model_id(self) -> str:
        return self._selected_model_id

    @property
    def selected_model_label(self) -> str:
        spec = self._specs.get(self._selected_model_id)
        return spec.label if spec else self._selected_model_id

    def _package_signature(self, package: Path) -> tuple:
        if not package.is_dir():
            return ()
        try:
            return tuple(
                (
                    item.relative_to(package).as_posix(),
                    item.stat().st_size,
                    item.stat().st_mtime_ns,
                )
                for item in sorted(package.rglob("*"))
                if item.is_file()
            )
        except OSError:
            return ()

    def _is_installed(self, model_id: str) -> bool:
        spec = self._specs.get(model_id)
        if spec is None:
            return False
        package = self.manager._target_dir(spec, self.model_root)
        signature = self._package_signature(package)
        cached = self._validation_cache.get(model_id)
        if cached is not None and cached[0] == signature:
            return cached[1]
        valid = self.manager._validate_package(package, spec)
        self._validation_cache[model_id] = (signature, valid)
        return valid

    @property
    def is_model_installed(self) -> bool:
        return self._is_installed(self._selected_model_id)

    def set_model_id(self, model_id: str) -> None:
        if model_id not in self._specs:
            raise ValueError(f"模型目录中不存在：{model_id}")
        if not self._is_installed(model_id):
            raise RuntimeError(
                f"{self._specs[model_id].label} 尚未安装或文件校验未通过，不能设为当前模型。"
            )
        if model_id != self._selected_model_id:
            self._selected_model_id = model_id
            self._engine = None
            self._engine_model_id = ""

    def _active_engine(self):
        if not self.is_model_installed:
            raise RuntimeError(
                f"当前模型 {self.selected_model_label} 尚未安装。"
                "请先在设置中导入或安装模型包；翻译时不会自动联网下载模型。"
            )
        if self._engine is not None and self._engine_model_id == self._selected_model_id:
            return self._engine
        spec = self._specs[self._selected_model_id]
        if spec.runtime == "ctranslate2-m2m100":
            package = self.manager._target_dir(spec, self.model_root)
            engine = M2M100TranslationEngine(package)
        elif spec.runtime == "ctranslate2-marian":
            engine = CTranslate2TranslationEngine(self.model_root)
        else:
            raise RuntimeError(f"暂不支持模型运行时：{spec.runtime}")
        self._engine = engine
        self._engine_model_id = self._selected_model_id
        return engine

    def initialize(self) -> str:
        """Preload the selected installed model when its runtime supports eager loading."""
        if not self.is_model_installed:
            return "当前翻译模型尚未安装，已跳过预加载"
        spec = self._specs[self._selected_model_id]
        if spec.runtime == "ctranslate2-m2m100":
            self._active_engine().initialize()
            return f"{spec.label} 已加载到内存"
        return f"{spec.label} 按语言方向按需加载，首次翻译时初始化"

    def translate(self, text: str, source: str, target: str) -> str:
        spec = self._specs.get(self._selected_model_id)
        if spec is not None and spec.runtime == "ctranslate2-marian":
            detected_source = detect_source_language(text) if source == "auto" else source
            if (detected_source, target) != (spec.source, spec.target):
                raise RuntimeError(
                    f"当前选择的模型只支持 {spec.source} → {spec.target}，"
                    f"当前请求为 {detected_source} → {target}。"
                )
            source = detected_source
        return self._active_engine().translate(text, source, target)

    def available_directions(self) -> set[TranslationDirection]:
        if not self.is_model_installed:
            return set()
        spec = self._specs[self._selected_model_id]
        if spec.runtime == "ctranslate2-m2m100":
            return {
                (source, target)
                for source in M2M100_LANGUAGE_NAMES
                for target in M2M100_LANGUAGE_NAMES
                if source != target
            }
        return {(spec.source, spec.target)}
