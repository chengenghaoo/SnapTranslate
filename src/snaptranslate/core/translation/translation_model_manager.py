"""Verified, atomic installer for offline CTranslate2 translation packages."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Callable

_REQUIRED_TOKENIZER_FILES = ("tokenizer_config.json", "vocab.json", "source.spm", "target.spm")
_CHUNK_SIZE = 1024 * 256
_MAX_ARCHIVE_FILES = 256
_MAX_UNPACKED_BYTES = 2 * 1024 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class TranslationModelSpec:
    model_id: str
    source: str
    target: str
    label: str
    upstream_model: str
    upstream_revision: str
    license: str
    archive_url: str | None
    archive_sha256: str | None
    archive_size: int | None = None
    source_prefix: str = ""
    runtime: str = "ctranslate2-marian"
    is_default: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TranslationModelSpec":
        runtime = str(data.get("runtime", "ctranslate2-marian"))
        required = ("model_id", "label", "upstream_model", "upstream_revision", "license")
        if runtime == "ctranslate2-marian":
            required += ("source", "target")
        missing = [key for key in required if not data.get(key)]
        if missing:
            raise ValueError("模型目录缺少字段：" + ", ".join(missing))
        if runtime not in ("ctranslate2-marian", "ctranslate2-m2m100"):
            raise ValueError(f"不支持的模型运行时：{runtime}")
        model_id = str(data["model_id"])
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,80}", model_id):
            raise ValueError(f"非法模型 ID：{model_id}")
        digest = data.get("archive_sha256")
        if digest is not None and not re.fullmatch(r"[0-9a-f]{64}", str(digest)):
            raise ValueError(f"{model_id} 的 SHA-256 格式无效")
        size = data.get("archive_size")
        if size is not None and int(size) < 1:
            raise ValueError(f"{model_id} 的 archive_size 必须大于 0")
        return cls(
            model_id=model_id,
            source=str(data.get("source", "")),
            target=str(data.get("target", "")),
            label=str(data["label"]),
            upstream_model=str(data["upstream_model"]),
            upstream_revision=str(data["upstream_revision"]),
            license=str(data["license"]),
            archive_url=str(data["archive_url"]) if data.get("archive_url") else None,
            archive_sha256=str(digest) if digest else None,
            archive_size=int(size) if size is not None else None,
            source_prefix=str(data.get("source_prefix", "")),
            runtime=runtime,
            is_default=bool(data.get("is_default", False)),
        )

class TranslationModelManager:
    """Verified model installer; progress callback receives (downloaded, total)."""

    def __init__(self, model_root: Path, catalog_path: Path,
                 download_root: Path | None = None, opener: Callable[..., Any] | None = None):
        self.model_root = Path(model_root)
        self.catalog_path = Path(catalog_path)
        self.download_root = Path(download_root or self.model_root / ".downloads")
        self._opener = opener or urllib.request.urlopen

    def list_models(self) -> list[TranslationModelSpec]:
        if not self.catalog_path.is_file():
            raise FileNotFoundError(f"找不到翻译模型目录：{self.catalog_path}")
        data = json.loads(self.catalog_path.read_text(encoding="utf-8"))
        if data.get("schema_version") != 1 or not isinstance(data.get("models"), list):
            raise ValueError("不支持的翻译模型目录格式")
        specs = [TranslationModelSpec.from_dict(item) for item in data["models"]]
        ids = [item.model_id for item in specs]
        if len(ids) != len(set(ids)):
            raise ValueError("翻译模型目录中存在重复 model_id")
        return specs

    def _spec(self, model_id: str) -> TranslationModelSpec:
        for spec in self.list_models():
            if spec.model_id == model_id:
                return spec
        raise ValueError(f"模型目录中不存在：{model_id}")

    @staticmethod
    def _target_dir(spec: TranslationModelSpec, root: Path) -> Path:
        # Keep historical Marian paths; multilingual packages use stable model IDs.
        if spec.runtime == "ctranslate2-marian":
            return root / f"{spec.source}-{spec.target}"
        return root / spec.model_id

    @staticmethod
    def _is_cancelled(token: Any | None) -> bool:
        if token is None:
            return False
        if callable(token):
            return bool(token())
        is_set = getattr(token, "is_set", None)
        if callable(is_set):
            return bool(is_set())
        return bool(getattr(token, "cancelled", False))

    @staticmethod
    def _validate_package(path: Path, spec: TranslationModelSpec) -> bool:
        model = path / "model"
        tokenizer = path / "tokenizer"
        if not model.is_dir() or not tokenizer.is_dir():
            return False
        metadata_path = path / "package.json"
        if not metadata_path.is_file():
            return False
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        common_valid = (
            metadata.get("model_id") == spec.model_id
            and metadata.get("upstream_revision") == spec.upstream_revision
            and metadata.get("license") == spec.license
        )
        if not common_valid:
            return False
        if spec.runtime == "ctranslate2-marian":
            return (
                metadata.get("source") == spec.source
                and metadata.get("target") == spec.target
                and metadata.get("source_prefix", "") == spec.source_prefix
                and all((tokenizer / name).is_file() for name in _REQUIRED_TOKENIZER_FILES)
            )
        if spec.runtime == "ctranslate2-m2m100":
            return (
                metadata.get("runtime") == "CTranslate2"
                and metadata.get("compute_type") == "int8"
                and metadata.get("device") == "cpu"
                and (model / "model.bin").is_file()
                and (tokenizer / "tokenizer_config.json").is_file()
                and (tokenizer / "vocab.json").is_file()
                and (tokenizer / "sentencepiece.bpe.model").is_file()
                and TranslationModelManager._verify_package_manifest(path)
            )
        return False

    @staticmethod
    def _verify_package_manifest(path: Path) -> bool:
        manifest_path = path / "files.sha256.json"
        if not manifest_path.is_file():
            return False
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        if not isinstance(manifest, dict) or not manifest:
            return False
        actual_files = {
            item.relative_to(path).as_posix()
            for item in path.rglob("*")
            if item.is_file() and item != manifest_path
        }
        if set(manifest) != actual_files:
            return False
        for relative, expected in manifest.items():
            relative_path = PurePosixPath(str(relative))
            if relative_path.is_absolute() or any(part in ("", ".", "..") for part in relative_path.parts):
                return False
            if not re.fullmatch(r"[0-9a-f]{64}", str(expected)):
                return False
            file_path = path.joinpath(*relative_path.parts)
            digest = hashlib.sha256()
            try:
                with file_path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(_CHUNK_SIZE), b""):
                        digest.update(chunk)
            except OSError:
                return False
            if digest.hexdigest() != expected:
                return False
        return True

    def installed_models(self) -> list[str]:
        return [
            spec.model_id for spec in self.list_models()
            if self._validate_package(self._target_dir(spec, self.model_root), spec)
        ]

    def _download(self, spec: TranslationModelSpec, destination: Path,
                  progress: Callable[[int, int], None] | None, cancel_token: Any | None) -> None:
        """Download a verified archive, resuming an existing .part file when supported."""
        if not spec.archive_url or not spec.archive_sha256:
            raise RuntimeError(
                f"{spec.label} 的安装包尚未发布。上传模型包后，需要在模型目录中配置 HTTPS 地址和 SHA-256。"
            )
        if not spec.archive_url.startswith("https://"):
            raise ValueError("模型安装包只允许使用 HTTPS 下载地址")

        destination.parent.mkdir(parents=True, exist_ok=True)
        if self._is_cancelled(cancel_token):
            raise InterruptedError("用户取消了模型下载")

        offset = destination.stat().st_size if destination.is_file() else 0
        if spec.archive_size is not None and offset > spec.archive_size:
            destination.unlink(missing_ok=True)
            offset = 0

        # A complete partial file can be reused without downloading it again.
        if offset and spec.archive_size is not None and offset == spec.archive_size:
            digest = hashlib.sha256()
            with destination.open("rb") as existing:
                for chunk in iter(lambda: existing.read(_CHUNK_SIZE), b""):
                    digest.update(chunk)
            if digest.hexdigest() == spec.archive_sha256:
                if progress is not None:
                    progress(offset, spec.archive_size)
                return
            destination.unlink(missing_ok=True)
            offset = 0

        headers = {"Accept-Encoding": "identity", "User-Agent": "SnapTranslate"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        request = urllib.request.Request(spec.archive_url, headers=headers, method="GET")
        try:
            response_context = self._opener(request, timeout=60)
        except urllib.error.HTTPError as exc:
            if exc.code != 416 or not offset:
                raise
            exc.close()
            digest = hashlib.sha256()
            with destination.open("rb") as existing:
                for chunk in iter(lambda: existing.read(_CHUNK_SIZE), b""):
                    digest.update(chunk)
            if (
                digest.hexdigest() == spec.archive_sha256
                and (spec.archive_size is None or offset == spec.archive_size)
            ):
                if progress is not None:
                    progress(offset, spec.archive_size or offset)
                return
            destination.unlink(missing_ok=True)
            return self._download(spec, destination, progress, cancel_token)

        with response_context as response:
            status = getattr(response, "status", None)
            if status is None:
                getcode = getattr(response, "getcode", None)
                status = getcode() if callable(getcode) else 200

            if status == 206:
                content_range = response.headers.get("Content-Range", "")
                match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+|\*)", content_range.strip())
                if (
                    not match
                    or int(match.group(1)) != offset
                    or int(match.group(2)) < int(match.group(1))
                ):
                    destination.unlink(missing_ok=True)
                    raise ValueError(
                        "模型服务器返回了无效的断点续传范围，已清除临时文件；再次下载会从头开始"
                    )
                total = int(match.group(3)) if match.group(3) != "*" else (
                    spec.archive_size or 0
                )
                mode = "ab" if offset else "wb"
                downloaded = offset
            elif status == 200:
                # The host ignored Range; restart cleanly instead of appending a full response.
                mode = "wb"
                downloaded = 0
                total = int(response.headers.get("Content-Length", "0") or 0)
                if spec.archive_size is not None:
                    total = spec.archive_size
            else:
                raise RuntimeError(f"模型服务器返回 HTTP {status}，无法下载模型")

            if spec.archive_size is not None:
                if total and total != spec.archive_size:
                    raise ValueError(
                        f"模型服务器文件大小与目录配置不一致：{total} != {spec.archive_size}"
                    )
                total = spec.archive_size

            digest = hashlib.sha256()
            if mode == "ab":
                with destination.open("rb") as existing:
                    for chunk in iter(lambda: existing.read(_CHUNK_SIZE), b""):
                        digest.update(chunk)

            exceeded_size = False
            with destination.open(mode) as output:
                while True:
                    if self._is_cancelled(cancel_token):
                        raise InterruptedError(
                            f"用户取消了模型下载；已保留 {downloaded} 字节，下次可继续下载"
                        )
                    chunk = response.read(_CHUNK_SIZE)
                    if not chunk:
                        break
                    output.write(chunk)
                    digest.update(chunk)
                    downloaded += len(chunk)
                    if total and downloaded > total:
                        exceeded_size = True
                        break
                    if progress is not None:
                        progress(downloaded, total)

        # On Windows an open file cannot be deleted. Wait until the writer has
        # exited its context before removing an oversized or corrupt archive.
        if exceeded_size:
            destination.unlink(missing_ok=True)
            raise ValueError("模型安装包 SHA-256/文件大小校验失败：服务器发送的数据超过了声明的文件大小")

        if total and downloaded < total:
            raise InterruptedError(
                f"模型下载意外中断；已保留 {downloaded}/{total} 字节，再次点击下载即可续传"
            )
        actual_digest = digest.hexdigest()
        if actual_digest != spec.archive_sha256:
            destination.unlink(missing_ok=True)
            raise ValueError(
                f"模型安装包 SHA-256 校验失败：期望 {spec.archive_sha256}，实际 {actual_digest}。"
                "已删除不完整或损坏的下载文件，请重新下载。"
            )
        if spec.archive_size is not None and downloaded != spec.archive_size:
            destination.unlink(missing_ok=True)
            raise ValueError(
                f"模型安装包大小不匹配：期望 {spec.archive_size}，实际 {downloaded}。"
                "已删除损坏的下载文件，请重新下载。"
            )

    @staticmethod
    def _safe_extract(archive: Path, destination: Path) -> None:
        resolved = destination.resolve()
        with zipfile.ZipFile(archive) as bundle:
            members = bundle.infolist()
            if len(members) > _MAX_ARCHIVE_FILES:
                raise ValueError("模型压缩包文件数量异常")
            if sum(item.file_size for item in members) > _MAX_UNPACKED_BYTES:
                raise ValueError("模型压缩包解压体积超过安全上限")
            for item in members:
                name = item.filename.replace("\\", "/")
                relative = PurePosixPath(name)
                mode = item.external_attr >> 16
                if (relative.is_absolute() or not relative.parts
                    or any(part in ("", ".", "..") for part in relative.parts)
                    or (mode & 0o170000) == 0o120000):
                    raise ValueError(f"模型压缩包包含不安全路径：{item.filename}")
                target = (destination / Path(*relative.parts)).resolve()
                if target != resolved and resolved not in target.parents:
                    raise ValueError(f"模型压缩包路径越界：{item.filename}")
            bundle.extractall(destination)

    def install(self, model_id: str,
                progress_callback: Callable[[int, int], None] | None = None,
                cancel_token: Any | None = None) -> bool:
        spec = self._spec(model_id)
        target = self._target_dir(spec, self.model_root)
        if self._validate_package(target, spec):
            return False
        self.model_root.mkdir(parents=True, exist_ok=True)
        self.download_root.mkdir(parents=True, exist_ok=True)
        # Keep the partial archive outside TemporaryDirectory so a later run can resume it.
        archive = self.download_root / f"{model_id}.zip.part"
        with tempfile.TemporaryDirectory(prefix=f"{model_id}-", dir=self.download_root) as temp:
            staging = Path(temp) / "staging"
            staging.mkdir()
            self._download(spec, archive, progress_callback, cancel_token)
            if self._is_cancelled(cancel_token):
                raise InterruptedError("用户取消了模型安装")
            self._safe_extract(archive, staging)
            if not self._validate_package(staging, spec):
                archive.unlink(missing_ok=True)
                raise ValueError("模型安装包内容不完整，或包内元数据与模型目录不匹配")
            backup = self.model_root / f".{target.name}.backup"
            if backup.exists():
                shutil.rmtree(backup)
            had_previous = target.exists()
            if had_previous:
                os.replace(target, backup)
            try:
                os.replace(staging, target)
            except Exception:
                if had_previous and backup.exists():
                    os.replace(backup, target)
                raise
            else:
                if backup.exists():
                    shutil.rmtree(backup)
                archive.unlink(missing_ok=True)
        return True

    def import_archive(self, model_id: str, archive_path: Path) -> bool:
        """Validate and atomically install a user-provided model ZIP archive."""
        spec = self._spec(model_id)
        archive_path = Path(archive_path)
        if not archive_path.is_file():
            raise FileNotFoundError(f"找不到模型 ZIP 文件：{archive_path}")
        target = self._target_dir(spec, self.model_root)
        self.model_root.mkdir(parents=True, exist_ok=True)
        self.download_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=f"{model_id}-import-", dir=self.download_root) as temp:
            staging = Path(temp) / "staging"
            staging.mkdir()
            self._safe_extract(archive_path, staging)
            if not self._validate_package(staging, spec):
                raise ValueError(
                    "导入失败：ZIP 内容不完整，或模型 ID、语言方向、版本、许可证与模型目录不匹配。"
                )
            backup = self.model_root / f".{target.name}.backup"
            if backup.exists():
                shutil.rmtree(backup)
            had_previous = target.exists()
            if had_previous:
                os.replace(target, backup)
            try:
                os.replace(staging, target)
            except Exception:
                if had_previous and backup.exists():
                    os.replace(backup, target)
                raise
            else:
                if backup.exists():
                    shutil.rmtree(backup)
        return True

    def remove(self, model_id: str) -> bool:
        spec = self._spec(model_id)
        if spec.is_default:
            raise RuntimeError(f"{spec.label} 是默认基础模型，不能卸载。")
        target = self._target_dir(spec, self.model_root)
        if not target.exists():
            return False
        if not self._validate_package(target, spec):
            raise RuntimeError("模型目录未通过完整性验证，拒绝自动删除")
        shutil.rmtree(target)
        return True
