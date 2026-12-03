"""Download and install offline Argos language packages for Chinese/English/Japanese."""

from __future__ import annotations

import sys

try:
    import argostranslate.package
except ImportError:
    print('请先安装翻译依赖：py -m pip install -e ".[translation]"')
    raise SystemExit(1)


def main() -> int:
    print("正在获取 Argos Translate 语言包目录（仅安装阶段需要网络）…")
    argostranslate.package.update_package_index()
    available = argostranslate.package.get_available_packages()
    required = {("zh", "en"), ("en", "zh"), ("ja", "en"), ("en", "ja")}
    installed = 0

    for source, target in sorted(required):
        package = next(
            (
                item for item in available
                if item.from_code == source and item.to_code == target
            ),
            None,
        )
        if package is None:
            print(f"未找到语言包：{source} → {target}")
            continue
        print(f"下载并安装：{source} → {target}")
        package_path = package.download()
        argostranslate.package.install_from_path(package_path)
        installed += 1

    if installed == 0:
        print("没有安装任何语言包，请检查网络或 Argos 语言包目录。")
        return 1

    print(f"完成：安装了 {installed} 个语言包。之后翻译可离线运行。")
    print("中文/日文互译会通过英文中转，质量和速度取决于已安装模型。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
