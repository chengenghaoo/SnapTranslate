"""Select an installed offline translation package by stable model ID."""

from __future__ import annotations

from pathlib import Path

from snaptranslate.core.translation.ctranslate2_engine import CTranslate2TranslationEngine
from snaptranslate.core.translation.engine import TranslationDirection
from snaptranslate.core.translation.language import M2M100_LANGUAGE_NAMES
from snaptranslate.core.translation.m2m100_engine import M2M100TranslationEngine
from snaptranslate.core.translation.translation_model_manager import TranslationModelManager


class ModelBasedTranslationEngine:
    """Route translation requests to the selected, already-installed local model."""

    def __init__(self, model_root: Path, catalog_path: Path, default_model_id: str = "m2m100-418m-int8") -> None:
        self.model_root = Path(model_root)
        self.manager = TranslationModelManager(self.model_root, Path(catalog_path))
        self._specs = {spec.model_id: spec for spec in self.manager.list_models()}
        self._selected_model_id = default_model_id if default_model_id in self._specs else next(iter(self._specs), "")
        self._engine = None
        self._engine_model_id = ""

    @property
    def selected_model_id(self) -> str:
        return self._selected_model_id

    @property
    def is_model_installed(self) -> bool:
        spec = self._specs.get(self._selected_model_id)
        if spec is None:
            return False
        package = self.manager._target_dir(spec, self.model_root)
        return self.manager._validate_package(package, spec)

    def set_model_id(self, model_id: str) -> None:
        if model_id not in self._specs:
            raise ValueError(f"模型目录中不存在：{model_id}")
        spec = self._specs[model_id]
        package = self.manager._target_dir(spec, self.model_root)
        if not self.manager._validate_package(package, spec):
            raise RuntimeError(f"{spec.label} 尚未安装或文件校验未通过，不能设为当前模型。")
        if model_id != self._selected_model_id:
            self._selected_model_id = model_id
            self._engine = None
            self._engine_model_id = ""

    def _active_engine(self):
        if not self.is_model_installed:
            spec = self._specs.get(self._selected_model_id)
            label = spec.label if spec else self._selected_model_id
            raise RuntimeError(f"当前模型 {label} 尚未安装。请先在设置中导入或安装模型包；翻译时不会自动联网下载模型。")
        if self._engine is not None and self._engine_model_id == self._selected_model_id:
            return self._engine
        spec = self._specs[self._selected_model_id]
        if spec.runtime == "ctranslate2-m2m100":
            engine = M2M100TranslationEngine(self.manager._target_dir(spec, self.model_root))
        elif spec.runtime == "ctranslate2-marian":
            engine = CTranslate2TranslationEngine(self.model_root)
        else:
            raise RuntimeError(f"暂不支持模型运行时：{spec.runtime}")
        self._engine = engine
        self._engine_model_id = self._selected_model_id
        return engine

    def translate(self, text: str, source: str, target: str) -> str:
        return self._active_engine().translate(text, source, target)

    def available_directions(self) -> set[TranslationDirection]:
        if not self.is_model_installed:
            return set()
        spec = self._specs[self._selected_model_id]
        if spec.runtime == "ctranslate2-m2m100":
            return {(source, target) for source in M2M100_LANGUAGE_NAMES for target in M2M100_LANGUAGE_NAMES if source != target}
        return self._active_engine().available_directions()
