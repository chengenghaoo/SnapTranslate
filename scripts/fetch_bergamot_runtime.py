"""Fetch and verify the pinned Mozilla Bergamot WebAssembly runtime.

This is a build/setup utility, not a runtime network dependency. The desktop app
must ship the resulting .wasm file next to the vendored JavaScript glue.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import BinaryIO
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "vendor" / "bergamot" / "engine.lock.json"
DEFAULT_OUTPUT = ROOT / "vendor" / "bergamot" / "bergamot-translator.wasm"
CHUNK_SIZE = 1024 * 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def copy_stream(source: BinaryIO, destination: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with destination.open("wb") as output:
        while chunk := source.read(CHUNK_SIZE):
            output.write(chunk)
            digest.update(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


def load_lock(path: Path = LOCK_PATH) -> dict[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("wasmMajorVersion") != 4 or payload.get("modelMajorVersion") != 3:
        raise ValueError("Unsupported Bergamot runtime/model compatibility lock.")
    attachment = payload.get("attachment")
    decompressed = payload.get("decompressed")
    if not isinstance(attachment, dict) or not isinstance(decompressed, dict):
        raise ValueError("Runtime lock is missing artifact metadata.")
    if not str(attachment.get("url", "")).startswith(
        "https://firefox-settings-attachments.cdn.mozilla.net/"
    ):
        raise ValueError("Runtime URL is not an approved Mozilla attachment URL.")
    return payload


def fetch_runtime(lock: dict[str, object], output: Path) -> Path:
    try:
        import zstandard
    except ImportError as exc:
        raise RuntimeError(
            "Fetching the Bergamot runtime requires zstandard. "
            "Install the build extra with: py -m pip install -e '.[bergamot-build]'"
        ) from exc

    attachment = lock["attachment"]
    decompressed = lock["decompressed"]
    assert isinstance(attachment, dict) and isinstance(decompressed, dict)

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".bergamot-runtime-", dir=output.parent) as temp:
        temp_dir = Path(temp)
        compressed_path = temp_dir / str(attachment["filename"])
        wasm_path = temp_dir / str(decompressed["filename"])

        request = Request(
            str(attachment["url"]),
            headers={"User-Agent": "SnapTranslate/0.1 (pinned runtime fetcher)"},
        )
        with urlopen(request, timeout=60) as response:
            compressed_size, compressed_hash = copy_stream(response, compressed_path)

        if compressed_size != int(attachment["size"]):
            raise RuntimeError(
                f"Compressed runtime size mismatch: expected {attachment['size']}, "
                f"received {compressed_size}."
            )
        if compressed_hash.lower() != str(attachment["sha256"]).lower():
            raise RuntimeError("Compressed Bergamot WASM SHA-256 verification failed.")

        decompressor = zstandard.ZstdDecompressor()
        with compressed_path.open("rb") as source:
            with decompressor.stream_reader(source) as reader:
                wasm_size, wasm_hash = copy_stream(reader, wasm_path)

        if wasm_size != int(decompressed["size"]):
            raise RuntimeError(
                f"Decompressed runtime size mismatch: expected {decompressed['size']}, "
                f"received {wasm_size}."
            )
        if wasm_hash.lower() != str(decompressed["sha256"]).lower():
            raise RuntimeError("Decompressed Bergamot WASM SHA-256 verification failed.")

        # Replace only after both compressed and decompressed artifacts are verified.
        staged = output.with_name(output.name + ".tmp")
        try:
            staged.write_bytes(wasm_path.read_bytes())
            os.replace(staged, output)
        finally:
            staged.unlink(missing_ok=True)

    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    lock = load_lock()
    output = fetch_runtime(lock, args.output)
    print(
        json.dumps(
            {
                "status": "verified",
                "path": str(output),
                "size": output.stat().st_size,
                "sha256": sha256_file(output),
                "wasmMajorVersion": lock["wasmMajorVersion"],
                "modelMajorVersion": lock["modelMajorVersion"],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
