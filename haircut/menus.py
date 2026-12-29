"""메뉴 이름을 커트, 펌, 염색으로 나눈다.

예산 비교에는 누구나 낼 수 있는 단품 가격만 쓴다. 학생이나 어르신 전용 가격,
앞머리만 다듬는 가격, 여러 시술을 묶은 가격은 메뉴에는 보여 주되 비교에서 뺀다.
"""
import html
import re
import unicodedata

KINDS = {"cut": "커트", "perm": "펌", "color": "염색"}

_KIND_PATTERNS = {
    "cut": re.compile(r"커트|컷|이발|조발"),
    "perm": re.compile(r"파마|펌|퍼머"),
    "color": re.compile(r"염색|뿌염|컬러|칼라"),
}
_NOT_HAIR = re.compile(r"눈썹|네일|젤|왁싱|동물|피부")
_PARTIAL = re.compile(r"앞머리|다운펌|다운파마")
_LIMITED = re.compile(
    r"학생|초등|중고|청소년|주니어|어린이|아동|유아|소아|키즈"
    r"|경로|노인|어르신|실버|우대|\d+\s*세|군인|장애|할인|조조|모닝"
)
_EVERYONE = re.compile(r"성인|일반|대인|어른")


def clean(text):
    text = html.unescape(html.unescape(text or ""))
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text)).strip()


def parse_price(text):
    digits = re.sub(r"[,\s원]", "", text or "")
    if not digits.isdigit() or int(digits) == 0:
        return None
    return int(digits)


def classify(name):
    """(시술, 비교에 쓸 수 있는지)를 돌려준다. 머리 시술이 아니면 (None, False)."""
    if _NOT_HAIR.search(name):
        return None, False
    hits = [kind for kind, pattern in _KIND_PATTERNS.items() if pattern.search(name)]
    if len(hits) != 1:
        return None, False
    limited = _LIMITED.search(name) and not _EVERYONE.search(name)
    return hits[0], not (limited or _PARTIAL.search(name))


def cheapest(menus, kind):
    """그 시술의 비교 가능한 메뉴 가운데 가장 싼 것. 없으면 None."""
    options = [m for m in menus if m["price"] and classify(m["name"]) == (kind, True)]
    return min(options, key=lambda m: m["price"]) if options else None
