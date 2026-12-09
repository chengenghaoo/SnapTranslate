# SnapTranslate

SnapTranslate 是一款面向 Windows 的本地离线截图 OCR 与翻译桌面应用，使用 PySide6 构建。

## 产品原则

- **完全离线翻译**：模型安装完成后，截图翻译和文本翻译均在本机运行，不调用在线翻译 API。
- **CPU 优先**：不要求 NVIDIA CUDA，普通 Windows 电脑也应可运行。
- **按需安装模型**：设置中只提供两个模型。
- **本地隐私**：截图、识别文本和翻译内容不会上传。
- **会话内最近任务**：只保存在当前程序进程内，退出程序后自动清空。

## 翻译模型

| 模型 | 定位 | 安装方式 |
| --- | --- | --- |
| M2M100 418M INT8 | 默认基础模型 | 默认模型包 |
| M2M100 1.2B INT8 | 可选高精度模型 | 用户按需下载或导入 ZIP |

两个模型均使用 CTranslate2 CPU INT8 运行时。应用不再提供 Argos、Bergamot、OPUS-MT 或其他实验性翻译后端。不会通过英语中转来伪装缺失的直译能力。

模型目录位于 `models/translation_catalog.json`。模型权重不提交到 Git 源码；模型包通过 GitHub Release 分发，并在安装时校验包内文件清单。1.2B 模型包的下载地址和 SHA-256 记录在模型目录中。

## 开发环境

要求 Windows 10/11、Python 3.13 64 位和 Git。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -e ".[dev,ocr,translation-ctranslate2]"
py main.py
```

如果 PowerShell 不允许激活虚拟环境，可以直接调用：

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,ocr,translation-ctranslate2]"
.\.venv\Scripts\python.exe main.py
```

## 文档

- [开发流程与工程约定](docs/development.md)
- [翻译模型选型与架构决策](docs/translation-model-selection.md)
- [M2M100 模型构建、验证与评估](docs/m2m100-local-evaluation.md)
- [Windows 安装程序构建与验收](docs/windows-packaging.md)

## 模型包维护

只有在需要重新构建模型包时，才安装转换工具依赖：

```powershell
py -m pip install -e ".[translation-convert]"
```

构建 M2M100 模型包：

```powershell
py scripts/build_m2m100_package.py --help
```

验证模型包完整性及离线推理：

```powershell
py scripts/verify_m2m100_package.py --package-dir "路径\到\模型包目录"
```

## Windows 安装程序

Windows 安装程序的构建要求、命令和验收清单见 [Windows 安装程序文档](docs/windows-packaging.md)。

## 测试

```powershell
py -m pytest -v
```

## 主要目录

- `src/snaptranslate/core/ocr/`：PaddleOCR 本地 OCR。
- `src/snaptranslate/core/translation/`：M2M100 与模型包管理。
- `src/snaptranslate/ui/`：桌面界面、截图工作流和后台任务。
- `models/`：翻译模型目录配置。
- `scripts/`：模型包构建、离线验证和 OCR 验证工具。
- `tests/`：自动化测试。
