# PyInstaller spec for the Windows x64 one-folder application.
# Build from the repository root with:
#   python -m PyInstaller --noconfirm --clean installer/SnapTranslate.spec

import importlib.metadata as importlib_metadata
from pathlib import Path

from packaging.requirements import Requirement
from PyInstaller.utils.hooks import collect_all, copy_metadata

ROOT = Path(SPECPATH).resolve().parent


def paddlex_extra_dependencies(*extras):
    """Distribution names PaddleX's availability check needs for `extras`."""
    names = set()
    for spec in importlib_metadata.requires("paddlex") or []:
        requirement = Requirement(spec)
        if requirement.marker is None or "extra" not in str(requirement.marker):
            continue
        if requirement.marker.evaluate({"extra": list(extras)}):
            names.add(requirement.name)
    return sorted(names)


def top_level_modules(distribution_name):
    normalized = distribution_name.lower().replace("_", "-")
    return sorted(
        module
        for module, distributions in importlib_metadata.packages_distributions().items()
        if "/" not in module
        and any(name.lower().replace("_", "-") == normalized for name in distributions)
    )


datas = [
    (str(ROOT / "models" / "translation_catalog.json"), "models"),
]
binaries = []
hiddenimports = []
metadata_packages = (
    "paddleocr",
    "paddlepaddle",
    "paddlex",
    "ctranslate2",
    "transformers",
    "sentencepiece",
)
for metadata_package in metadata_packages:
    datas += copy_metadata(metadata_package, recursive=True)

# PaddleOCR/PaddleX and the translation runtimes use dynamic imports and
# native libraries that static analysis cannot reliably discover.
for package in (
    "paddle",
    "paddleocr",
    "paddlex",
    "ctranslate2",
    "transformers",
    "sentencepiece",
):
    package_datas, package_binaries, package_hiddenimports = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hiddenimports

# PaddleX gates the OCR pipeline behind its "ocr"/"ocr-core" extras and decides
# availability with importlib.metadata, which only sees distributions that ship
# their metadata. PyInstaller does not follow extras, so without this the
# frozen app fails pipeline creation with a generic dependency error.
for extra_dependency in paddlex_extra_dependencies("ocr", "ocr-core"):
    try:
        importlib_metadata.distribution(extra_dependency)
    except importlib_metadata.PackageNotFoundError:
        continue
    datas += copy_metadata(extra_dependency, recursive=True)
    for module in top_level_modules(extra_dependency):
        module_datas, module_binaries, module_hiddenimports = collect_all(module)
        datas += module_datas
        binaries += module_binaries
        hiddenimports += module_hiddenimports

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "torch",
        "torchvision",
        "torchaudio",
        "tensorflow",
        "tensorflow_probability",
        "jax",
        "IPython",
        "notebook",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SnapTranslate",
    icon=str(ROOT / "installer" / "assets" / "SnapTranslate.ico"),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    contents_directory="_internal",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="SnapTranslate",
)
