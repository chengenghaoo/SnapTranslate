[CmdletBinding()]
param(
    [string]$DefaultModelDir = (Join-Path $env:LOCALAPPDATA "SnapTranslate\SnapTranslate\models\translation\m2m100-418m-int8"),
    [string]$OcrModelDir = (Join-Path $env:USERPROFILE ".paddlex\official_models")
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

# Prefer the repository virtual environment when it exists.
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (Test-Path $VenvPython) {
    $Python = $VenvPython
} else {
    $Python = (Get-Command python -ErrorAction Stop).Source
}

$ModelId = "m2m100-418m-int8"
$PayloadDir = Join-Path $RepoRoot "installer\payload\models\translation\$ModelId"
$OcrModelIds = @("PP-OCRv5_mobile_det", "PP-OCRv5_mobile_rec")
$OcrPayloadRoot = Join-Path $RepoRoot "installer\payload\models\ocr"
$InstallerScript = Join-Path $RepoRoot "installer\SnapTranslate.iss"
$SpecFile = Join-Path $RepoRoot "installer\SnapTranslate.spec"

if (-not (Test-Path (Join-Path $DefaultModelDir "package.json"))) {
    throw ("Default 418M model package was not found: " + $DefaultModelDir +
        [Environment]::NewLine +
        "Pass -DefaultModelDir with the verified m2m100-418m-int8 package directory.")
}

# The installer pre-seeds the PaddleX cache so the first OCR run stays offline.
# Without these weights PaddleOCR would download them on first use.
foreach ($OcrModelId in $OcrModelIds) {
    $OcrSource = Join-Path $OcrModelDir $OcrModelId
    if (-not (Test-Path (Join-Path $OcrSource "inference.pdiparams"))) {
        throw ("PaddleOCR model weights were not found: " + $OcrSource +
            [Environment]::NewLine +
            "Run the OCR validation scripts once to populate the PaddleX cache, " +
            "or pass -OcrModelDir with the directory that contains them.")
    }
}

Write-Host "[1/5] Verifying the bundled 418M model package..." -ForegroundColor Cyan
& $Python "scripts/verify_m2m100_package.py" "--package-dir" $DefaultModelDir
if ($LASTEXITCODE -ne 0) {
    throw "Model package verification failed. Build stopped."
}

Write-Host "[2/5] Staging model files for the installer..." -ForegroundColor Cyan
if (Test-Path $PayloadDir) {
    Remove-Item $PayloadDir -Recurse -Force
}
New-Item -ItemType Directory -Path $PayloadDir -Force | Out-Null
Copy-Item -Path (Join-Path $DefaultModelDir "*") -Destination $PayloadDir -Recurse -Force

if (Test-Path $OcrPayloadRoot) {
    Remove-Item $OcrPayloadRoot -Recurse -Force
}
foreach ($OcrModelId in $OcrModelIds) {
    $OcrTarget = Join-Path $OcrPayloadRoot $OcrModelId
    New-Item -ItemType Directory -Path $OcrTarget -Force | Out-Null
    Copy-Item -Path (Join-Path (Join-Path $OcrModelDir $OcrModelId) "*") -Destination $OcrTarget -Recurse -Force
}

Write-Host "[3/5] Generating the Windows icon from the app sidebar logo..." -ForegroundColor Cyan
& $Python "scripts/generate_windows_icon.py"
if ($LASTEXITCODE -ne 0) {
    throw "Windows icon generation failed."
}
$IconFile = Join-Path $RepoRoot "installer\assets\SnapTranslate.ico"
if (-not (Test-Path $IconFile)) {
    throw "Windows icon file was not generated: $IconFile"
}

Write-Host "[4/5] Building the Windows application with PyInstaller..." -ForegroundColor Cyan
& $Python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    throw 'PyInstaller is missing. Install dependencies with: python -m pip install -e ".[ocr,translation-ctranslate2,packaging]"'
}
& $Python -m PyInstaller --noconfirm --distpath (Join-Path $RepoRoot "dist") --workpath (Join-Path $RepoRoot "build\pyinstaller") $SpecFile
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed."
}

Write-Host "[5/5] Compiling the Inno Setup installer..." -ForegroundColor Cyan
$IsccCommand = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
$Iscc = if ($IsccCommand) { $IsccCommand.Source } else { $null }

if (-not $Iscc) {
    $ProgramFilesX86 = [Environment]::GetFolderPath("ProgramFilesX86")
    $ProgramFiles = [Environment]::GetFolderPath("ProgramFiles")
    $Candidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 7\ISCC.exe"),
        (Join-Path $ProgramFilesX86 "Inno Setup 7\ISCC.exe"),
        (Join-Path $ProgramFiles "Inno Setup 7\ISCC.exe"),
        (Join-Path $ProgramFilesX86 "Inno Setup 6\ISCC.exe"),
        (Join-Path $ProgramFiles "Inno Setup 6\ISCC.exe")
    )
    $Iscc = $Candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $Iscc) {
    throw "Inno Setup compiler (ISCC.exe) was not found. Install Inno Setup 6 or 7 and run this script again."
}

$VersionCommand = "import tomllib; print(tomllib.loads(open('pyproject.toml', encoding='utf-8').read())['project']['version'])"
$AppVersion = & $Python -c $VersionCommand
if ($LASTEXITCODE -ne 0 -or -not $AppVersion) {
    throw "Could not read the application version from pyproject.toml."
}
$AppVersion = $AppVersion.Trim()

& $Iscc "/DAppVersion=$AppVersion" $InstallerScript
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup compilation failed."
}

$Output = Join-Path $RepoRoot "dist\installer\SnapTranslate-Setup-$AppVersion-x64.exe"
if (-not (Test-Path $Output)) {
    throw "The installer output was not created: $Output"
}

Write-Host ""
Write-Host "Installer build completed successfully:" -ForegroundColor Green
Write-Host $Output
