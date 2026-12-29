"""공유 그림(1200x630)을 그린다. 동네마다 그 동네에서 자르는 말과 값을 적는다. Pillow 가 없으면 이미 그려 둔 한 장을 쓴다."""
import random
import shutil
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "assets" / "Hahmlet-SemiBold.ttf"
CAPE, INK, HAIR, SOFT, PIN = "#e4eae2", "#1f1813", "#3a2a20", "#55564d", "#b8301c"

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None


def available():
    return Image is not None


@lru_cache
def _font(size):
    return ImageFont.truetype(str(FONT), size)


def _fit(text, size, width):
    while size > 30 and _font(size).getlength(text) > width:
        size -= 4
    return _font(size)


def _hair(pen, box, mask, floor, rng):
    """글자 획의 아래 끝에서 머리카락을 늘어뜨린다."""
    left, top, right, bottom = box
    for x in range(int(left), min(int(right), 1199), 4):
        ink = mask.crop((x, int(top), x + 1, int(bottom))).getbbox()
        if not ink:
            continue
        y = int(top) + ink[3] - 1
        end = y + (floor - y) * rng.uniform(0.45, 1)
        bend, points = rng.uniform(-14, 14), []
        for i in range(13):
            t = i / 12
            points.append((x + bend * t * t, y + (end - y) * t))
        pen.line(points, fill=HAIR, width=2)


def draw(path, title, words, price, note):
    image = Image.new("RGB", (1200, 630), CAPE)
    pen, rng = ImageDraw.Draw(image), random.Random(title)
    pen.text((70, 48), title, font=_fit(title, 60, 1060), fill=INK)
    x, y, size = 70, 150, 92
    line = "  ".join(words)
    font = _fit(line, size, 1060)
    for word in words:
        mask = Image.new("1", image.size)
        ImageDraw.Draw(mask).text((x, y), word, font=font, fill=1)
        _hair(pen, font.getbbox(word, anchor="la") and (x, y, x + font.getlength(word), y + font.size * 1.4), mask, 470, rng)
        pen.text((x, y), word, font=font, fill=INK)
        x += font.getlength(word + "  ")
    pen.line([(0, 482), (1200, 482)], fill=INK, width=3)
    pen.text((70, 500), price, font=_fit(price, 48, 1060), fill=PIN)
    pen.text((70, 572), note, font=_fit(note, 28, 1060), fill=SOFT)
    image.quantize(64).save(path)


def draw_all(site, home, folder):
    from . import render  # 서로 부르므로 여기서 가져온다.
    folder.mkdir(parents=True)
    if not available():
        shutil.copy(ROOT / "assets" / "share.png", folder / "home.png")
        return
    mark = "예시 자료" if site["sample"] else "출처: GenRank.com, 행정안전부 착한가격업소 현황"
    words = render.cut_words(home, 3) or ["가성비", "꼼꼼한 상담"]
    draw(folder / "home.png", "커트 얼마예요?", words, "이 말을 자르면, 커트 값은 남아 있을까요?", mark)
    talk = site["talk"]
    if talk["clear"] and not site["sample"]:
        draw(folder / "found.png", f"싸거나 적당하다고 한 AI 답 {talk['cheap']}개", ["합리적인", "가성비"],
             f"그중 {talk['bare']}개에는 금액이 없었습니다", mark)
    for place in site["places"]:
        name = render.full_name(place)
        words = render.cut_words(place, 3)
        draw(folder / f"{place['slug']}.png", f"{name} 커트 얼마예요?", words or ["커트 값"], render.price_line(place), mark)
