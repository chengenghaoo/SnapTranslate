[CmdletBinding()]
param(
    [string]$DefaultModelDir = (Join-Path $env:LOCALAPPDATA "SnapTranslate\SnapTranslate\models\translation\m2m100-418m-int8")
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (Test-Path $VenvPython) {
    $Python = $VenvPython
} else {
    $Python = (Get-Command python -ErrorAction Stop).Source
}
$ModelId = "m2m100-418m-int8"
$PayloadDir = Join-Path $RepoRoot "installer\payload\models\translation\$ModelId"
$InstallerScript = Join-Path $RepoRoot "installer\SnapTranslate.iss"
$SpecFile = Join-Path $RepoRoot "installer\SnapTranslate.spec"

if (-not (Test-Path (Join-Path $DefaultModelDir "package.json"))) {
    throw ("找不到默认 418M 模型包：" + $DefaultModelDir + [Environment]::NewLine +
        "请使用 -DefaultModelDir 指定已验证的 m2m100-418m-int8 模型目录。")
}

Write-Host "[1/4] 验证内置 418M 模型包..." -ForegroundColor Cyan
& $Python "scripts/verify_m2m100_package.py" "--package-dir" $DefaultModelDir
if ($LASTEXITCODE -ne 0) {
    throw "418M 模型包验证失败，已停止打包。"
}

Write-Host "[2/4] 准备安装程序模型资源..." -ForegroundColor Cyan
if (Test-Path $PayloadDir) {
    Remove-Item $PayloadDir -Recurse -Force
}
New-Item -ItemType Directory -Path $PayloadDir -Force | Out-Null
Copy-Item -Path (Join-Path $DefaultModelDir "*") -Destination $PayloadDir -Recurse -Force

Write-Host "[3/4] 使用 PyInstaller 构建 Windows 程序..." -ForegroundColor Cyan
& $Python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    throw '缺少 PyInstaller。请先运行：python -m pip install -e ".[ocr,translation-ctranslate2,packaging]"'
}
& $Python -m PyInstaller --noconfirm --clean --distpath (Join-Path $RepoRoot "dist") --workpath (Join-Path $RepoRoot "build\pyinstaller") $SpecFile
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller 构建失败。"
}

Write-Host "[4/4] 编译 Inno Setup 安装程序..." -ForegroundColor Cyan
$IsccCommand = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
$Iscc = if ($IsccCommand) { $IsccCommand.Source } else { $null }

if (-not $Iscc) {
    $Candidates = @(
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
    )
    $Iscc = $Candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $Iscc) {
    throw "找不到 Inno Setup 6 的 ISCC.exe。请安装 Inno Setup 6 后重新运行。"
}

$AppVersion = & $Python -c "import tomllib; print(tomllib.loads(open('pyproject.toml', encoding='utf-8').read())['project']['version'])"
if ($LASTEXITCODE -ne 0 -or -not $AppVersion) {
    throw "无法从 pyproject.toml 读取应用版本。"
}

& $Iscc "/DAppVersion=$AppVersion" $InstallerScript
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup 编译失败。"
}

$Output = Join-Path $RepoRoot "dist\installer\SnapTranslate-Setup-$AppVersion-x64.exe"
if (-not (Test-Path $Output)) {
    throw "安装程序未生成：$Output"
}

Write-Host ""
Write-Host "安装程序构建成功：" -ForegroundColor Green
Write-Host $Output
