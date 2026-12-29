"""예약 전에 확인할 수 없는 말을 찾는다. 낱말 목록은 words.json 에 있고 브라우저도 같은 것을 쓴다."""
import json
import re
from pathlib import Path

RULES = json.loads((Path(__file__).parent / "words.json").read_text(encoding="utf-8"))
MONEY = re.compile("|".join(RULES["money"]))
_KEEP = [MONEY, *map(re.compile, RULES["keep"])]
_NOT = re.compile(RULES["not"])
_WORD = re.compile(r"[가-힣A-Za-z0-9]")
# "=" 로 시작하는 규칙은 어절의 첫머리에서만 맞는다.
_CUT = [(kind, p.startswith("="), re.compile(p.removeprefix("=")))
        for kind in ("value", "praise") for p in RULES[kind]]


def spans(text, names=()):
    """자를 자리를 [(시작, 끝, 갈래)] 로 돌려준다. 금액과 names(가게 이름)에 걸치면 자르지 않는다."""
    kept = [m.span() for p in _KEEP for m in p.finditer(text)]
    for name in names:
        at = text.find(name)
        while name and at >= 0:
            kept.append((at, at + len(name)))
            at = text.find(name, at + 1)
    found = []
    for kind, head, pattern in _CUT:
        for m in pattern.finditer(text):
            start, end = m.span()
            if head and start and _WORD.match(text[start - 1]):
                continue
            while start and _WORD.match(text[start - 1]):
                start -= 1
            if _NOT.match(text[end:]) or re.search(r"지$", text[start:end]) and text[end:].lstrip().startswith("않"):
                continue
            if any(start < b and a < end for a, b in kept):
                continue
            found.append((start, end, kind))
    found.sort(key=lambda s: (s[0], -s[1]))
    out = []
    for start, end, kind in found:
        if out and start < out[-1][1]:
            out[-1] = (out[-1][0], max(end, out[-1][1]), out[-1][2])
        else:
            out.append((start, end, kind))
    return out


def pieces(text, names=()):
    """[(글, 갈래 또는 None)]"""
    out, at = [], 0
    for start, end, kind in spans(text, names):
        out += [(text[at:start], None)] if start > at else []
        out.append((text[start:end], kind))
        at = end
    return out + ([(text[at:], None)] if at < len(text) else [])
