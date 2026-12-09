"""Windows global hotkey registration using RegisterHotKey."""

from __future__ import annotations

import ctypes
import os

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal
from PySide6.QtWidgets import QApplication


class GlobalHotkey(QObject, QAbstractNativeEventFilter):
    """Register a system-wide shortcut on Windows and emit activated when pressed."""

    activated = Signal()
    _next_hotkey_id = 0x5354

    def __init__(self, shortcut: str) -> None:
        QObject.__init__(self)
        QAbstractNativeEventFilter.__init__(self)
        self.shortcut = shortcut
        self.hotkey_id = GlobalHotkey._next_hotkey_id
        GlobalHotkey._next_hotkey_id += 1
        self._registered = False
        self._app = QApplication.instance()
        if self._app is None:
            raise RuntimeError("QApplication must exist before registering a global shortcut.")
        if os.name == "nt":
            self._register_windows()
        else:
            raise RuntimeError("Global shortcuts are currently supported on Windows only.")

    @staticmethod
    def _parse_shortcut(shortcut: str) -> tuple[int, int]:
        parts = [part.strip().lower() for part in shortcut.split("+") if part.strip()]
        if not parts:
            raise ValueError("快捷键不能为空。")
        modifiers = 0x4000  # MOD_NOREPEAT
        key_name = parts[-1]
        for modifier in parts[:-1]:
            modifier = modifier.replace(" ", "").replace("-", "").replace("_", "")
            if modifier in {"ctrl", "control"}:
                modifiers |= 0x0002
            elif modifier == "alt":
                modifiers |= 0x0001
            elif modifier == "shift":
                modifiers |= 0x0004
            elif modifier in {"win", "meta"}:
                modifiers |= 0x0008
            else:
                raise ValueError(f"不支持的快捷键修饰键：{modifier}")
        if len(key_name) == 1:
            key = ord(key_name.upper())
        else:
            key_name = key_name.replace(" ", "").replace("-", "").replace("_", "")
            names = {
                "backspace": 0x08, "tab": 0x09, "enter": 0x0D,
                "return": 0x0D, "pause": 0x13, "capslock": 0x14,
                "esc": 0x1B, "escape": 0x1B, "space": 0x20,
                "pageup": 0x21, "pagedown": 0x22, "end": 0x23,
                "home": 0x24, "left": 0x25, "up": 0x26,
                "right": 0x27, "down": 0x28, "print": 0x2C,
                "printscreen": 0x2C, "insert": 0x2D, "delete": 0x2E,
                "numlock": 0x90, "scrolllock": 0x91, "menu": 0x5D,
                "help": 0x2F,
                **{f"f{i}": 0x70 + i - 1 for i in range(1, 13)},
            }
            if key_name not in names:
                raise ValueError(f"不支持的按键：{key_name}")
            key = names[key_name]
        if len(parts) == 1:
            raise ValueError("全局快捷键至少需要一个 Ctrl、Alt、Shift 或 Win 修饰键。")
        return modifiers, key

    @staticmethod
    def _registration_error_message(shortcut: str, error_code: int) -> str:
        if error_code == 1409:  # ERROR_HOTKEY_ALREADY_REGISTERED
            return (
                f"快捷键 {shortcut} 已被其他程序占用（Windows 错误 1409）。"
                "请在设置中更换快捷键。"
            )
        return (
            f"无法注册全局快捷键 {shortcut}（Windows 错误代码 {error_code}）。"
            "请尝试更换快捷键后重试。"
        )

    def _register_windows(self) -> None:
        modifiers, key = self._parse_shortcut(self.shortcut)
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        ctypes.set_last_error(0)
        if not user32.RegisterHotKey(None, self.hotkey_id, modifiers, key):
            error_code = ctypes.get_last_error()
            raise RuntimeError(
                self._registration_error_message(self.shortcut, error_code)
            )
        self._registered = True
        self._app.installNativeEventFilter(self)

    def nativeEventFilter(self, event_type, message):  # noqa: N802
        if event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = ctypes.cast(int(message), ctypes.POINTER(_MSG)).contents
            if msg.message == 0x0312 and msg.wParam == self.hotkey_id:
                self.activated.emit()
                return True, 0
        return False, 0

    def close(self) -> None:
        if self._registered:
            self._app.removeNativeEventFilter(self)
            ctypes.windll.user32.UnregisterHotKey(None, self.hotkey_id)
            self._registered = False


class _MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", ctypes.c_void_p), ("message", ctypes.c_uint),
        ("wParam", ctypes.c_size_t), ("lParam", ctypes.c_ssize_t),
        ("time", ctypes.c_uint), ("pt_x", ctypes.c_long), ("pt_y", ctypes.c_long),
    ]
