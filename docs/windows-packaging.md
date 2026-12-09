# Windows installer build

SnapTranslate is packaged as a PyInstaller **one-folder** application and then wrapped in an Inno Setup installer. The one-folder layout is intentional: PaddlePaddle, PaddleOCR, CTranslate2, and Qt ship native libraries and data files that are more reliable in this layout than in a single-file executable.

## Build prerequisites

- Windows 10/11 x64
- Python 3.13 x64 and the project virtual environment
- A verified local `m2m100-418m-int8` package
- A populated PaddleX model cache containing `PP-OCRv5_mobile_det` and `PP-OCRv5_mobile_rec`
- Inno Setup 6 or 7 (the `ISCC.exe` compiler)

Install the runtime and packaging dependencies in the project environment:

```powershell
python -m pip install -e ".[ocr,translation-ctranslate2,packaging]"
```

The build script looks for the default model in the application's normal per-user model directory:

```text
%LOCALAPPDATA%\SnapTranslate\SnapTranslate\models\translation\m2m100-418m-int8
```

If the verified package is stored elsewhere, pass its directory explicitly:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows_installer.ps1 -DefaultModelDir "D:\Models\m2m100-418m-int8"
```

Run the normal command when the model is in the default location:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows_installer.ps1
```

The script verifies the 418M package before building, stages a local copy under the ignored `installer/payload/` directory, generates and validates the multi-size Windows icon, builds the application with PyInstaller (reusing its build cache between runs), and compiles the installer with Inno Setup 6 or 7.

Expected output:

```text
dist\installer\SnapTranslate-Setup-0.1.0-x64.exe
```

The version is read from `pyproject.toml`.

## Install and data behavior

- The application is installed per-user under `%LOCALAPPDATA%\Programs\SnapTranslate`; administrator permission is not required.
- The built-in 418M model is installed into the same Qt `AppLocalDataLocation` used by the application.
- The 418M model is preserved when SnapTranslate is uninstalled.
- The optional 1.2B model is **not** included. It remains a user-initiated download/import.
- Application settings and user model data are not placed inside the application installation directory.

## First-run OCR note

The installer includes the application runtime, the default 418M translation model, and the
PP-OCRv5 mobile detection and recognition weights. The OCR weights are written into the
PaddleX model cache at `%USERPROFILE%\.paddlex\official_models`. PaddleX treats an existing
model directory as cached and skips every download, so the first OCR run works with no
network access.

The build script stages these weights from the local PaddleX cache. Run the OCR validation
scripts once on the build machine to populate that cache, or point the script at another
directory:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows_installer.ps1 -OcrModelDir "D:\Models\paddlex\official_models"
```

## Acceptance checklist

Test the generated installer on a clean Windows x64 environment:

1. Install as a standard user and launch from the Start menu.
2. Confirm the 418M model is detected as installed and text translation works.
3. Confirm screenshot OCR works on the first run without any network access.
4. Disable network access and verify text translation and OCR still work.
5. Download the optional 1.2B model, close the application during download, relaunch, and verify resume behavior.
6. Switch to 418M and verify the 1.2B model can be completely uninstalled.
7. Uninstall SnapTranslate and confirm the application is removed while the per-user model data remains.

Code signing is not configured yet. Windows may display a SmartScreen reputation warning for an unsigned installer.
