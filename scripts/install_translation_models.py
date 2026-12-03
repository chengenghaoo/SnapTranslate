"""Interactively install only the Argos translation directions the user selects."""

from __future__ import annotations

import argparse
import sys
from time import monotonic

from snaptranslate.core.translation.argos_package_manager import ArgosPackageManager, SUPPORTED_DIRECTIONS


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="按需安装 SnapTranslate 的离线翻译语言包。")
    parser.add_argument("--from", dest="source", help="源语言代码，例如 zh")
    parser.add_argument("--to", dest="target", help="目标语言代码，例如 en")
    parser.add_argument("--list", action="store_true", help="刷新目录并列出安装状态")
    return parser


def _print_status(manager: ArgosPackageManager) -> None:
    installed = manager.installed_directions()
    available = manager.available_directions()
    print()
    print("支持的翻译方向：", flush=True)
    for index, direction in enumerate(SUPPORTED_DIRECTIONS, start=1):
        pair = (direction.source, direction.target)
        if pair in installed:
            status = "已安装"
        elif pair in available:
            status = "可安装"
        else:
            status = "目录中暂无"
        label = f"  {index}. {direction.label} ({direction.source} → {direction.target}) [{status}]"
        print(label, flush=True)


def _choose_direction(manager: ArgosPackageManager) -> tuple[str, str] | None:
    installed = manager.installed_directions()
    available = manager.available_directions()
    choices = [
        direction
        for direction in SUPPORTED_DIRECTIONS
        if (direction.source, direction.target) in available
        and (direction.source, direction.target) not in installed
    ]
    if not choices:
        print("没有可安装的新语言方向。", flush=True)
        return None
    print()
    print("请选择需要安装的方向（只安装所选项）：", flush=True)
    for index, direction in enumerate(choices, start=1):
        print(f"  {index}. {direction.label}", flush=True)
    print("  0. 退出", flush=True)
    answer = input("输入编号：").strip()
    if answer == "0":
        return None
    try:
        selected = choices[int(answer) - 1]
    except (ValueError, IndexError):
        print("编号无效。", flush=True)
        return None
    return selected.source, selected.target


def main() -> int:
    parser = _parser()
    args = parser.parse_args()
    if bool(args.source) != bool(args.target):
        parser.error("--from 和 --to 必须同时提供。")
    manager = ArgosPackageManager()
    print("正在刷新语言包目录（仅此步骤需要网络）……", flush=True)
    started = monotonic()
    try:
        manager.refresh_catalog()
    except Exception as exc:
        print(f"获取语言包目录失败：{exc}", flush=True)
        return 1
    print(f"目录已更新，用时 {monotonic() - started:.1f} 秒。", flush=True)
    if args.list:
        _print_status(manager)
        return 0
    if args.source and args.target:
        direction = (args.source, args.target)
    else:
        _print_status(manager)
        direction = _choose_direction(manager)
        if direction is None:
            return 0
    source, target = direction
    started = monotonic()
    try:
        changed = manager.install_direction(
            source, target, on_status=lambda message: print(message, flush=True)
        )
    except Exception as exc:
        print(f"安装失败：{exc}", flush=True)
        return 1
    if changed:
        elapsed = monotonic() - started
        print(f"完成：{source} → {target}，总用时 {elapsed:.1f} 秒。", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
