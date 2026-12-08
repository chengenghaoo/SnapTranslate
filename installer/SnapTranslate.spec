# PyInstaller spec for the Windows x64 one-folder application.
# Build from the repository root with:
#   python -m PyInstaller --noconfirm --clean installer/SnapTranslate.spec

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, copy_metadata

ROOT = Path(SPECPATH).resolve().parent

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
for distribution in metadata_packages:
    datas += copy_metadata(distribution, recursive=True)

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
