from pathlib import Path

from snaptranslate.config.settings import get_user_data_dir


def test_user_data_dir_uses_local_app_data(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    assert get_user_data_dir() == tmp_path / "SnapTranslate"


def test_user_data_dir_falls_back_to_home(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)

    assert get_user_data_dir() == tmp_path / ".snaptranslate"
