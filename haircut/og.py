"""동네별 공유 그림(1200x630)을 그린다. Pillow 가 없으면 건너뛰고 공통 그림을 쓴다."""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "assets" / "DoHyeon-Regular.ttf"
NAVY, WHITE, YELLOW = "#17213f", "#ffffff", "#ffd84a"
RED, BLUE = "#cf1f3a", "#2456b8"

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None


def available():
    return Image is not None


def _stripes(draw, top, height):
    colors = [RED, WHITE, BLUE, WHITE]
    for i, x in enumerate(range(-60, 1260, 40)):
        draw.polygon([(x, top + height), (x + 40, top + height), (x + 40 + height, top),
                      (x + height, top)], fill=colors[i % 4])


def _fit(text, size, width):
    while size > 30:
        font = ImageFont.truetype(str(FONT), size)
        if font.getlength(text) <= width:
            return font
        size -= 4
    return font


def draw(path, title, price, note, sample):
    image = Image.new("RGB", (1200, 630), NAVY)
    pen = ImageDraw.Draw(image)
    _stripes(pen, 0, 36)
    pen.text((80, 100), title, font=_fit(title, 120, 1040), fill=WHITE)
    pen.text((80, 250), "커트 얼마예요?", font=ImageFont.truetype(str(FONT), 120), fill=WHITE)
    pen.line([(80, 425), (1120, 425)], fill="#5b6791", width=3)
    pen.text((80, 460), price, font=_fit(price, 64, 1040), fill=YELLOW)
    pen.text((80, 552), note + ("  [예시 자료]" if sample else ""),
             font=ImageFont.truetype(str(FONT), 32), fill="#c5cce3")
    image.save(path, optimize=True)


def price_line(place):
    cuts = [s["prices"]["cut"]["price"] for s in place["stores"] if s["prices"]["cut"]]
    if not cuts:
        return "공개된 커트 가격이 아직 없는 동네"
    return f"가격이 공개된 {len(cuts)}곳, {min(cuts):,}원부터"


def draw_all(site, folder):
    folder.mkdir(parents=True)
    if not available():
        shutil.copy(ROOT / "assets" / "share.png", folder / "home.png")
        return
    note = "가격 출처: 행정안전부 착한가격업소 현황"
    draw(folder / "home.png", "우리 동네", "내 예산에 맞는 미용실 고르기", note, False)
    for place in site["places"]:
        draw(folder / f"{place['slug']}.png", place["label"], price_line(place), note, site["sample"])
