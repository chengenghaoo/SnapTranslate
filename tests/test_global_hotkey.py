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
