"""Generate three deterministic, screenshot-style OCR test images.

Run from the repository root:
    py scripts/generate_ocr_realworld_samples.py

Outputs PNGs and a ground-truth manifest under artifacts/ocr_realworld/samples/.
All text and artwork are generated locally with Pillow.
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DIR = ROOT / "artifacts" / "ocr_realworld" / "samples"
MANIFEST_PATH = SAMPLE_DIR / "manifest.json"

FONT_CANDIDATES = {
    "zh": [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\simsun.ttc",
        r"C:\Windows\Fonts\arial.ttf",
    ],
    "ja": [
        r"C:\Windows\Fonts\meiryo.ttc",
        r"C:\Windows\Fonts\YuGothM.ttc",
        r"C:\Windows\Fonts\msgothic.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
    ],
    "en": [
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\calibri.ttf",
    ],
}


def load_font(language: str, size: int) -> ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES[language]:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size)
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size)
    except OSError as exc:
        raise FileNotFoundError(
            f"No usable {language} font found. Install a Windows UI font or update FONT_CANDIDATES."
        ) from exc


def draw_label(draw: ImageDraw.ImageDraw, rendered_text: list[str], xy: tuple[int, int], text: str, *, font: ImageFont.FreeTypeFont, fill: str) -> None:
    """Draw one OCR-visible label and record that exact source text as ground truth."""
    rendered_text.append(text)
    draw.text(xy, text, font=font, fill=fill)


def draw_webpage() -> tuple[dict[str, object], Image.Image]:
    image = Image.new("RGB", (1440, 900), "#f4f6f8")
    draw = ImageDraw.Draw(image)
    rendered_text: list[str] = []
    zh = load_font("zh", 30)
    body = load_font("zh", 25)
    en = load_font("en", 22)
    small = load_font("en", 18)

    draw.rectangle((0, 0, 1440, 86), fill="#172b4d")
    draw_label(draw, rendered_text, (72, 25), "SnapTranslate", font=load_font("en", 32), fill="white")
    draw_label(draw, rendered_text, (1050, 31), "PRODUCTS     DOCS     ABOUT", font=small, fill="#e8edf5")
    draw.rectangle((72, 126, 1368, 835), fill="white", outline="#d9e0e8", width=2)
    draw_label(draw, rendered_text, (120, 165), "SnapTranslate 离线翻译工具", font=zh, fill="#172b4d")
    draw_label(draw, rendered_text, (120, 225), "支持中文 English 日本語", font=body, fill="#344563")
    draw.line((120, 285, 1320, 285), fill="#d9e0e8", width=2)
    draw_label(draw, rendered_text, (120, 330), "本地识别截图文字，保护你的隐私。", font=body, fill="#253858")
    draw_label(draw, rendered_text, (120, 400), "Offline OCR  ·  Private translation  ·  CPU friendly", font=en, fill="#42526e")
    draw_label(draw, rendered_text, (120, 485), "使用步骤", font=zh, fill="#172b4d")
    draw_label(draw, rendered_text, (120, 545), "1. Capture a region of your screen.", font=en, fill="#344563")
    draw_label(draw, rendered_text, (120, 595), "2. Recognize text on your computer.", font=en, fill="#344563")
    draw_label(draw, rendered_text, (120, 645), "3. Translate without a network connection.", font=en, fill="#344563")
    draw.rounded_rectangle((120, 730, 360, 790), radius=8, fill="#1769aa")
    draw_label(draw, rendered_text, (160, 747), "Get started", font=small, fill="white")
    expected = "\n".join(rendered_text)
    return {"image": "01_webpage.png", "language": "zh", "expected": expected, "remove_whitespace": True}, image


def draw_software_dialog() -> tuple[dict[str, object], Image.Image]:
    image = Image.new("RGB", (1280, 820), "#e8edf2")
    draw = ImageDraw.Draw(image)
    rendered_text: list[str] = []
    draw.rectangle((0, 0, 1280, 58), fill="#dce3ea")
    draw_label(draw, rendered_text, (32, 17), "SnapTranslate Desktop", font=load_font("en", 20), fill="#253746")
    draw.rounded_rectangle((250, 115, 1030, 720), radius=14, fill="white", outline="#b7c3cf", width=2)
    draw_label(draw, rendered_text, (300, 155), "Settings", font=load_font("en", 34), fill="#202b36")
    draw.line((300, 215, 980, 215), fill="#e1e6eb", width=2)
    draw_label(draw, rendered_text, (300, 255), "Offline translation", font=load_font("en", 27), fill="#263746")
    draw_label(draw, rendered_text, (300, 315), "Source language: Japanese", font=load_font("en", 23), fill="#3b4b59")
    draw_label(draw, rendered_text, (300, 365), "Target language: Chinese", font=load_font("en", 23), fill="#3b4b59")
    draw.rectangle((302, 425, 324, 447), outline="#5b6b78", width=2)
    draw.line((306, 436, 312, 442), fill="#1677c8", width=3)
    draw.line((312, 442, 321, 429), fill="#1677c8", width=3)
    draw_label(draw, rendered_text, (340, 421), "Keep models on this device", font=load_font("en", 21), fill="#3b4b59")
    draw.rounded_rectangle((300, 500, 980, 560), radius=7, fill="#edf7ee")
    draw_label(draw, rendered_text, (325, 518), "Model status: Ready", font=load_font("en", 22), fill="#276738")
    draw.line((300, 620, 980, 620), fill="#e1e6eb", width=2)
    draw.rounded_rectangle((700, 650, 825, 700), radius=7, fill="#f3f5f7", outline="#c6d0d9")
    draw_label(draw, rendered_text, (733, 664), "Cancel", font=load_font("en", 19), fill="#354452")
    draw.rounded_rectangle((845, 650, 980, 700), radius=7, fill="#1769aa")
    draw_label(draw, rendered_text, (884, 664), "Apply", font=load_font("en", 19), fill="white")
    expected = "\n".join(rendered_text)
    return {"image": "02_software_dialog.png", "language": "en", "expected": expected, "remove_whitespace": False}, image


def draw_game_scene() -> tuple[dict[str, object], Image.Image]:
    image = Image.new("RGB", (1440, 900), "#182333")
    draw = ImageDraw.Draw(image)
    rendered_text: list[str] = []
    # Stylized game environment, intentionally without text in the background.
    draw.rectangle((0, 0, 1440, 900), fill="#26394a")
    draw.polygon([(0, 610), (360, 330), (650, 610)], fill="#354d5b")
    draw.polygon([(500, 610), (980, 250), (1440, 610)], fill="#405b68")
    draw.rectangle((0, 610, 1440, 900), fill="#172b36")
    for x in (130, 260, 1120, 1280):
        draw.rectangle((x, 470, x + 18, 700), fill="#101e29")
        draw.ellipse((x - 65, 410, x + 85, 560), fill="#1c303b")
    draw.rounded_rectangle((250, 65, 1190, 145), radius=8, fill="#101b27", outline="#8ba0ad", width=2)
    draw_label(draw, rendered_text, (300, 88), "MISSION UPDATE", font=load_font("en", 30), fill="#f0d58a")
    # Subtitle panel is high-contrast but placed over a visually busy scene.
    draw.rounded_rectangle((190, 650, 1250, 825), radius=14, fill="#080e16", outline="#91a1ad", width=2)
    draw_label(draw, rendered_text, (270, 685), "新しいエリアを探索してください", font=load_font("ja", 36), fill="white")
    draw_label(draw, rendered_text, (270, 755), "Press E to continue", font=load_font("en", 26), fill="#e8edf5")
    expected = "\n".join(rendered_text)
    return {"image": "03_game_subtitle.png", "language": "ja", "expected": expected, "remove_whitespace": True}, image


def main() -> int:
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    cases = []
    for build in (draw_webpage, draw_software_dialog, draw_game_scene):
        case, image = build()
        image.save(SAMPLE_DIR / str(case["image"]), format="PNG", optimize=True)
        cases.append(case)
        print(f"Generated {case['image']} ({image.width}x{image.height})")

    manifest = {"cases": cases}
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Ground-truth manifest: {MANIFEST_PATH}")
    print("Generated locally; no images or text are uploaded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
