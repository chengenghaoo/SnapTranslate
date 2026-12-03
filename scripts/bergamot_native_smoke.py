"""Smoke-test the compiled Bergamot Python extension.

This script runs in CI after the upstream native wheel is built and installed.
It intentionally does not download or load a translation model.
"""

from __future__ import annotations


def main() -> None:
    import bergamot
    import bergamot._bergamot as native

    config = bergamot.ServiceConfig(numWorkers=1, cacheSize=0, logLevel="off")
    service = bergamot.Service(config)

    if service is None:
        raise RuntimeError("Bergamot service initialization returned no instance.")

    print(f"Bergamot native extension: {native.__version__}")
    print("Bergamot native service initialized successfully.")


if __name__ == "__main__":
    main()
