"""Shared language helpers for translation providers."""

from __future__ import annotations

import re


SUPPORTED_LANGUAGES = ("zh", "en", "ja")


def detect_source_language(text: str) -> str:
    """Detect Chinese, Japanese, or English from the dominant script."""
    if re.search(r"[\u3040-\u30ff]", text):
        return "ja"
    if re.search(r"[\u4e00-\u9fff]", text):
        return "zh"
    if re.search(r"[A-Za-z]", text):
        return "en"
    raise RuntimeError("无法自动判断原文语言，请在语言列表中手动选择。")
