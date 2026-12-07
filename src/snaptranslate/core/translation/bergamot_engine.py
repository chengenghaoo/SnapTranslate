"""Local translation through the native Bergamot Python extension."""

from __future__ import annotations

import importlib.metadata
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any


def write_model_config(model_dir: Path) -> Path:
    """Create a native Bergamot config from a verified model-store manifest."""
    manifest_path = model_dir / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"模型目录缺少有效 manifest：{model_dir}") from exc

    files = manifest.get("files")
    if not isinstance(files, dict):
        raise RuntimeError("模型清单缺少文件索引。")

    def find_file(*keys: str, prefixes: tuple[str, ...] = ()) -> str | None:
        for key in keys:
            value = files.get(key)
            if value and (model_dir / value).is_file():
                return str(value)
        for value in files.values():
            name = Path(str(value)).name.lower()
            if any(name.startswith(prefix) for prefix in prefixes):
                if (model_dir / value).is_file():
                    return str(value)
        return None

    model_file = find_file("model", prefixes=("model.",))
    source_vocab = find_file("srcvocab", "source_vocab", prefixes=("srcvocab.",))
    target_vocab = find_file("trgvocab", "target_vocab", prefixes=("trgvocab.",))
    shared_vocab = find_file("vocab", prefixes=("vocab.",))
    source_vocab = source_vocab or shared_vocab
    target_vocab = target_vocab or shared_vocab
    shortlist = find_file("lex", "shortlist", prefixes=("lex.", "shortlist."))

    missing = [
        name for name, value in (
            ("model", model_file),
            ("source vocabulary", source_vocab),
            ("target vocabulary", target_vocab),
            ("shortlist", shortlist),
        ) if value is None
    ]
    if missing:
        raise RuntimeError("模型文件不完整，缺少：" + "、".join(missing))

    precision = "int8shiftAlphaAll" if "alphas" in model_file.lower() else "int8shiftAll"
    config = (
        "relative-paths: true\n"
        f"models:\n- {model_file}\n"
        "vocabs:\n"
        f"- {source_vocab}\n"
        f"- {target_vocab}\n"
        "shortlist:\n"
        f"- {shortlist}\n"
        "- false\n"
        "beam-size: 1\n"
        "normalize: 1.0\n"
        "word-penalty: 0\n"
        "max-length-break: 128\n"
        "mini-batch-words: 1024\n"
        "workspace: 128\n"
        "max-length-factor: 2.0\n"
        "skip-cost: true\n"
        "cpu-threads: 0\n"
        "quiet: true\n"
        "quiet-translation: true\n"
        f"gemm-precision: {precision}\n"
        "alignment: soft\n"
        'ssplit-prefix-file: ""\n'
    )
    config_path = model_dir / "config.bergamot.yml"
    config_path.write_text(config, encoding="utf-8")
    return config_path


def _load_native_extension() -> Any:
    """Load the extension without importing upstream bergamot/__init__.py.

    The upstream package initializer creates a global model repository and may
    fetch a registry on import. SnapTranslate owns model discovery and must not
    trigger hidden network access during translation.
    """
    try:
        distribution = importlib.metadata.distribution("bergamot")
    except importlib.metadata.PackageNotFoundError as exc:
        raise RuntimeError(
            "Bergamot 本地运行组件尚未安装。请先安装 SnapTranslate 提供的 "
            "Windows/Python 3.13 运行组件。"
        ) from exc

    package_dir = Path(distribution.locate_file("bergamot"))
    candidates = (
        *package_dir.glob("_bergamot*.pyd"),
        *package_dir.glob("_bergamot*.so"),
        *package_dir.glob("_bergamot*.dylib"),
    )
    extension = next(iter(candidates), None)
    if extension is None:
        raise RuntimeError("找不到 Bergamot 原生扩展 _bergamot。")

    module_name = "bergamot._bergamot"
    spec = importlib.util.spec_from_file_location(module_name, extension)
    if spec is None or spec.loader is None:
        raise RuntimeError("无法加载 Bergamot 原生扩展。")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(module_name, None)
        raise
    return module


class BergamotTranslationEngine:
    """Load and run installed direct-direction Mozilla models on the CPU."""

    def __init__(self, model_root: Path, native_module: Any | None = None) -> None:
        self.model_root = Path(model_root)
        self._native = native_module
        self._service: Any | None = None
        self._models: dict[tuple[str, str], Any] = {}

    def _load_native(self) -> Any:
        if self._native is None:
            self._native = _load_native_extension()
        return self._native

    def _service_instance(self) -> Any:
        if self._service is None:
            native = self._load_native()
            config = native.ServiceConfig(numWorkers=1, cacheSize=0, logLevel="off")
            self._service = native.Service(config)
        return self._service

    def _model_directory(self, source: str, target: str) -> Path:
        direction_dir = self.model_root / f"{source}-{target}"
        if not direction_dir.is_dir():
            raise RuntimeError(
                f"尚未安装 {source} → {target} 的直译模型，请在设置中单独下载该方向。"
            )
        candidates = sorted(
            (path for path in direction_dir.iterdir() if (path / "manifest.json").is_file()),
            key=lambda path: path.name,
        )
        for candidate in candidates:
            try:
                manifest = json.loads(
                    (candidate / "manifest.json").read_text(encoding="utf-8")
                )
            except (OSError, json.JSONDecodeError):
                continue
            if manifest.get("source") == source and manifest.get("target") == target:
                return candidate
        raise RuntimeError(f"{source} → {target} 模型文件不完整，请重新下载。")

    def _model(self, source: str, target: str) -> Any:
        direction = (source, target)
        if direction not in self._models:
            model_dir = self._model_directory(source, target)
            config_path = write_model_config(model_dir)
            self._models[direction] = self._service_instance().modelFromConfigPath(
                str(config_path)
            )
        return self._models[direction]

    def translate(self, text: str, source: str, target: str) -> str:
        content = text.strip()
        if not content or source == target:
            return content
        model = self._model(source, target)
        native = self._load_native()
        inputs = native.VectorString()
        inputs.append(content)
        responses = self._service_instance().translate(
            model, inputs, native.ResponseOptions()
        )
        if not responses:
            raise RuntimeError("Bergamot 没有返回翻译结果。")
        return str(responses[0].target.text)
