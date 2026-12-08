import pytest

from snaptranslate.ui.global_hotkey import GlobalHotkey


@pytest.mark.parametrize(
    ("shortcut", "expected"),
    [
        ("Ctrl+Shift+S", (0x4000 | 0x0002 | 0x0004, ord("S"))),
        ("Ctrl+O", (0x4000 | 0x0002, ord("O"))),
        ("Alt+F4", (0x4000 | 0x0001, 0x73)),
        ("Win+1", (0x4000 | 0x0008, ord("1"))),
        ("Ctrl+Left", (0x4000 | 0x0002, 0x25)),
        ("Alt+F12", (0x4000 | 0x0001, 0x7B)),
        ("Ctrl+Page Up", (0x4000 | 0x0002, 0x21)),
        ("Ctrl+Caps Lock", (0x4000 | 0x0002, 0x14)),
    ],
)
def test_parse_shortcut(shortcut: str, expected: tuple[int, int]) -> None:
    assert GlobalHotkey._parse_shortcut(shortcut) == expected


@pytest.mark.parametrize("shortcut", ["", "S", "Ctrl+Unknown", "Ctrl+Shift+F13"])
def test_reject_invalid_or_unmodified_shortcuts(shortcut: str) -> None:
    with pytest.raises(ValueError):
        GlobalHotkey._parse_shortcut(shortcut)


def test_hotkey_conflict_error_is_actionable() -> None:
    message = GlobalHotkey._registration_error_message("Ctrl+Shift+S", 1409)

    assert "Ctrl+Shift+S" in message
    assert "已被其他程序占用" in message
    assert "更换快捷键" in message


def test_other_hotkey_registration_errors_include_windows_code() -> None:
    message = GlobalHotkey._registration_error_message("Alt+F12", 5)

    assert "Alt+F12" in message
    assert "Windows 错误代码 5" in message
    assert "更换快捷键" in message
