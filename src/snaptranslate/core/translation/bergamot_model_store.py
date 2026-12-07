"""Mozilla Firefox Translations model registry and local model store.

The catalog is metadata-only: model weights are downloaded only after an explicit
user action. Registry file names are normalized to the keys expected by Bergamot.
"""

from __future__ import annotations

from dataclasses import dataclass
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any, Callable
from urllib.request import Request, urlopen


MODEL_REGISTRY_URL = (
    "https://storage.googleapis.com/"
    "moz-fx-translations-data--303e-prod-translations-data/db/models.json"
)
MODEL_LICENSE = "MPL-2.0"

# Mozilla's public GCS registry uses camelCase names for some artifacts, while
# Bergamot's model loader expects these canonical file types.
REGISTRY_FILE_KEYS = {
    "model": "model",
    "lexicalShortlist": "lex",
    "lex": "lex",
    "vocab": "vocab",
    "srcVocab": "srcvocab",
    "srcvocab": "srcvocab",
    "trgVocab": "trgvocab",
    "trgvocab": "trgvocab",
    "qualityModel": "qualityModel",
}


@dataclass(frozen=True, slots=True)
class BergamotArtifact:
    name: str
    url: str
    filename: str
    uncompressed_size: int | None = None
    uncompressed_sha256: str | None = None


@dataclass(frozen=True, slots=True)
class BergamotModel:
    source: str
    target: str
    architecture: str
    release_status: str
    artifacts: tuple[BergamotArtifact, ...]
    model_size: int | None
    model_sha256: str | None
    base_url: str

    @property
    def direction(self) -> tuple[str, str]:
        return self.source, self.target

    @property
    def label(self) -> str:
        return f"{self.source} → {self.target}"

    @property
    def model_id(self) -> str:
        return f"{self.source}-{self.target}:{self.architecture}:{self.model_sha256 or 'unknown'}"


ProgressCallback = Callable[[str, int, int], None]


def _release_rank(status: str) -> int:
    normalized = status.lower()
    if "release desktop" in normalized:
        return 4
    if normalized == "release":
        return 3
    if "release android" in normalized:
        return 2
    if "release" in normalized:
        return 1
    return 0


def _architecture_rank(architecture: str) -> int:
    return {"base": 3, "base-memory": 2, "tiny": 1}.get(architecture, 0)


def parse_model_registry(payload: dict[str, Any]) -> list[BergamotModel]:
    """Parse Mozilla's GCS registry, retaining released direct-direction models."""
    base_url = str(payload.get("baseUrl", "")).rstrip("/")
    if not base_url:
        raise ValueError("Mozilla 模型目录缺少 baseUrl。")

    models: list[BergamotModel] = []
    registry = payload.get("models")
    if not isinstance(registry, dict):
        raise ValueError("Mozilla 模型目录缺少有效的 models 字段。")

    for pair_entries in registry.values():
        if not isinstance(pair_entries, list):
            continue
        for entry in pair_entries:
            if not isinstance(entry, dict):
                continue
            status = str(entry.get("releaseStatus") or "")
            if _release_rank(status) == 0:
                continue

            source = str(entry.get("sourceLanguage") or "").lower()
            target = str(entry.get("targetLanguage") or "").lower()
            architecture = str(entry.get("architecture") or "")
            files = entry.get("files") or {}
            if not source or not target or not architecture or not isinstance(files, dict):
                continue

            artifacts: list[BergamotArtifact] = []
            model_size: int | None = None
            model_sha256: str | None = None
            seen_names: set[str] = set()
            for registry_name, raw_info in files.items():
                if not isinstance(raw_info, dict):
                    continue
                path = str(raw_info.get("path") or "")
                if not path:
                    continue
                name = REGISTRY_FILE_KEYS.get(str(registry_name))
                if name is None:
                    continue
                if name in seen_names:
                    raise ValueError(f"模型目录包含重复的 {name} 文件。")
                seen_names.add(name)

                filename = Path(path).name
                if filename.endswith(".gz"):
                    filename = filename[:-3]
                artifacts.append(
                    BergamotArtifact(
                        name=name,
                        url=f"{base_url}/{path.lstrip('/')}",
                        filename=filename,
                        uncompressed_size=raw_info.get("uncompressedSize"),
                        uncompressed_sha256=raw_info.get("uncompressedHash"),
                    )
                )
                if name == "model":
                    model_size = raw_info.get("uncompressedSize")
                    model_sha256 = raw_info.get("uncompressedHash")

            artifact_names = {item.name for item in artifacts}
            has_vocab = "vocab" in artifact_names or {
                "srcvocab", "trgvocab"
            }.issubset(artifact_names)
            if {"model", "lex"}.issubset(artifact_names) and has_vocab:
                models.append(
                    BergamotModel(
                        source=source,
                        target=target,
                        architecture=architecture,
                        release_status=status,
                        artifacts=tuple(artifacts),
                        model_size=model_size,
                        model_sha256=model_sha256,
                        base_url=base_url,
                    )
                )
    return models


def select_released_models(models: list[BergamotModel]) -> list[BergamotModel]:
    """Choose one stable model per direction, preferring desktop and quality."""
    selected: dict[tuple[str, str], BergamotModel] = {}
    for model in models:
        current = selected.get(model.direction)
        rank = (_release_rank(model.release_status), _architecture_rank(model.architecture))
        current_rank = (
            (_release_rank(current.release_status), _architecture_rank(current.architecture))
            if current else (-1, -1)
        )
        if rank > current_rank:
            selected[model.direction] = model
    return sorted(selected.values(), key=lambda item: (item.source, item.target))


class BergamotModelStore:
    """Download, verify, and store one Mozilla model direction outside the app folder."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = root or self.default_root()

    @staticmethod
    def default_root() -> Path:
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "SnapTranslate" / "models" / "bergamot"
        return Path.home() / ".local" / "share" / "SnapTranslate" / "models" / "bergamot"

    def model_path(self, model: BergamotModel) -> Path:
        return self.root / f"{model.source}-{model.target}" / model.architecture

    def is_installed(self, model: BergamotModel) -> bool:
        manifest_path = self.model_path(model) / "manifest.json"
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        return manifest.get("model_id") == model.model_id

    def installed_directions(self) -> set[tuple[str, str]]:
        installed: set[tuple[str, str]] = set()
        if not self.root.exists():
            return installed
        for manifest_path in self.root.glob("*/*/manifest.json"):
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                if manifest.get("model_id"):
                    installed.add((str(manifest["source"]), str(manifest["target"])))
            except (OSError, json.JSONDecodeError, KeyError):
                continue
        return installed

    def download(
        self,
        model: BergamotModel,
        on_progress: ProgressCallback | None = None,
    ) -> Path:
        if self.is_installed(model):
            return self.model_path(model)

        self.root.mkdir(parents=True, exist_ok=True)
        temp_dir = Path(tempfile.mkdtemp(prefix=".bergamot-", dir=self.root))
        destination = self.model_path(model)
        progress = on_progress or (lambda _name, _received, _total: None)
        try:
            manifest_files: dict[str, str] = {}
            for artifact in model.artifacts:
                compressed_path = temp_dir / (artifact.filename + ".download")
                request = Request(
                    artifact.url,
                    headers={"User-Agent": "SnapTranslate/0.1 (Bergamot model installer)"},
                )
                with urlopen(request, timeout=60) as response, compressed_path.open("wb") as output:
                    total = int(response.headers.get("Content-Length", "0") or 0)
                    received = 0
                    while True:
                        chunk = response.read(1024 * 128)
                        if not chunk:
                            break
                        output.write(chunk)
                        received += len(chunk)
                        progress(artifact.filename, received, total)

                output_path = temp_dir / artifact.filename
                digest = hashlib.sha256()
                uncompressed_size = 0
                if artifact.url.endswith(".gz"):
                    with gzip.open(compressed_path, "rb") as source_file:
                        with output_path.open("wb") as output:
                            while True:
                                chunk = source_file.read(1024 * 128)
                                if not chunk:
                                    break
                                output.write(chunk)
                                digest.update(chunk)
                                uncompressed_size += len(chunk)
                else:
                    with compressed_path.open("rb") as source_file:
                        with output_path.open("wb") as output:
                            while True:
                                chunk = source_file.read(1024 * 128)
                                if not chunk:
                                    break
                                output.write(chunk)
                                digest.update(chunk)
                                uncompressed_size += len(chunk)

                if artifact.uncompressed_size is not None:
                    if uncompressed_size != artifact.uncompressed_size:
                        raise RuntimeError(f"{artifact.filename} 文件大小校验失败。")
                if artifact.uncompressed_sha256:
                    if digest.hexdigest().lower() != artifact.uncompressed_sha256.lower():
                        raise RuntimeError(f"{artifact.filename} SHA-256 校验失败。")
                compressed_path.unlink(missing_ok=True)
                manifest_files[artifact.name] = artifact.filename

            manifest = {
                "provider": "Mozilla Firefox Translations",
                "license": MODEL_LICENSE,
                "model_id": model.model_id,
                "source": model.source,
                "target": model.target,
                "architecture": model.architecture,
                "release_status": model.release_status,
                "model_sha256": model.model_sha256,
                "files": manifest_files,
            }
            (temp_dir / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                shutil.rmtree(destination)
            os.replace(temp_dir, destination)
            return destination
        except Exception:
            shutil.rmtree(temp_dir, ignore_errors=True)
            raise


class BergamotModelCatalog:
    """Fetch Mozilla's public GCS model registry and expose direct language pairs."""

    def __init__(self, registry_url: str = MODEL_REGISTRY_URL) -> None:
        self.registry_url = registry_url

    def refresh(self) -> list[BergamotModel]:
        request = Request(
            self.registry_url,
            headers={"User-Agent": "SnapTranslate/0.1 (Bergamot model catalog)"},
        )
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return select_released_models(parse_model_registry(payload))
