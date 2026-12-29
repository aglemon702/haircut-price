"""AI 답에서 가게 이야기를 문장으로 나누고, 화면에 옮길 문장과 셀 거리를 고른다.

어느 가게 이야기인지, 권하는 말인지 분명하지 않으면 싣지 않는다. 매주 사람 손 없이 고르기 때문이다.
"""
import re

from .quotes import _DEAL, _LINK, _Names, _plain, extract
from .words import pieces, spans

SHORT, LONG = 24, 130  # 화면에 옮기는 문장의 글자 수. 인용은 200자를 넘기지 않기로 했다.
MONEY = re.compile(
    r"(?:\d[\d,.]*\s*만\s*(?:\d[\d,]*\s*천?\s*)?|\d[\d,.]*\s*천\s*|\d[\d,]*\s*)원|₩\s*\d"
    r"|\d{1,3},\d00(?=\s*(?:~|-|–|부터|\||$))", re.M)
_PAIR = re.compile(r"([가-힣]+[한은인운된난])\s(상담|응대|시술|케어|관리|서비스|손길|손질|설명|실력|시스템|감각|감성|진단|기술|만족도)")
_BULLET = re.compile(r"\s*(?:[-*•]|\d+\.)\s")
_LEAD = re.compile(r"^(?:[-•*#\s]|\d+\.\s)+")
_TAG = re.compile(r"^(?:특징|추천|장점|강점|추천\s?(?:이유|포인트|대상|시술|스타일)|포인트|주요\s?특징)\s*[:：]\s*")

# 가게가 어떻다는 말이 아니라 고르는 기준이나 싸게 받는 요령을 적은 문장이다.
_CRITERIA = re.compile(
    r"(?:중요|선호)[가-힣]*\s(?:[가-힣]+\s)?(?:기준|조건|요소|분위기|스타일)|\([^)]*가성비[^)]*\).*(?:따라|달라)"
    r"|가성비\s등\s.*따라|취향에\s따라|알려\s?주시면|말씀해\s?주")
_TIP = re.compile(r"할인|이벤트|쿠폰|미리\s예약하|커뮤니티|게시물|훨씬\s|더욱?\s(?:합리적|저렴)")
# 말한 때나 조건이 붙은 문장, 나쁜 평이 섞인 문장은 한 줄만 떼어 옮기면 뜻이 달라진다.
_UNFIT = re.compile(
    r"다만|하지만|지만|반면|않|아쉬|불친절|불만|비싸|단점|오래된|예전|몇\s년|확인이?\s(?:필요|안|못|되지)|폐업|이전했"
    r"|https?:|www\.|[|<>{}\[\]]|\d{2,4}-\d{3,4}(?:-\d{4})?|평점|별점|\d\.\d|원하(?:신다|시는|는|면)|찾(?:으신|는다)면|[?]"
    r"|따라|비교|대비|정보|검색|이\s외|그\s외|모두|곳들|출처|들입니다|요라?는\s|\.라고|예시|예:|등이\s있|한편|또한|이곳|해당")
# 사람 이름이 들어갈 수 있는 자리. "대표 원장"처럼 자리를 가리키는 말만 있으면 괜찮다.
_PERSON = re.compile(r"([가-힣A-Za-z]+)\s?(?:부|대표\s?|수석\s?)?(?:원장|디자이너|실장|선생|점장|쌤)")
_ROLE = {"대표", "전담", "담당", "남자", "여자", "남성", "여성", "경력", "베테랑", "수석", "헤어", "전문", "부",
         "한", "명의", "실력파", "숙련된", "출신", "인", "이상", "대", "연차", "고연차", "실력", "있는", "좋은", "꼼꼼한",
         "친절한", "뛰어난", "의", "차", "년차", "스타", "모든", "각", "샵", "개인", "지정", "여러", "소속"}
_SHOPLIKE = re.compile(r"[가-힣A-Za-z&]+(?:헤어|미용실|살롱|헤어샵|바버샵)(?:\s?[가-힣]+점)?|[가-힣A-Za-z]{2,}점(?=[은는이가의,\s])")
_GENERIC = re.compile(r"^(?:동네|개인|남성|여성|예약제|프라이빗|전문|대형|소형|브랜드|인|맨즈|염색|가족|체인|추천|이|한|두피|이용|전|후|시|반|단)*(?:헤어|미용실|살롱|헤어샵|바버샵)$|^(?:장|강|단|특|중|초|시|평)점$")


def clean(text):
    """출처 표시와 링크를 걷어 낸 답."""
    text = re.split(r"\n\s*\[1\]\s*\[[^\]]+\]\(", text or "")[0]
    text = re.sub(r"\[(?:\d+(?:,\s*)?)+\]", "", text)
    text = _LINK.sub(lambda m: "" if re.fullmatch(r"[\w.-]+\.[a-z]{2,}(?:/\S*)?", m[1]) else m[1], text)
    text = re.sub(r"\(\s*https?://[^)]*\)|https?://\S+", "", text)
    return re.sub(r"\(\s*\)", "", text)


def sentences(line):
    if line.lstrip().startswith("|") or line.count(" | ") >= 2:
        return [line.strip()]
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=\S)", line) if s.strip()]


def units(text, names):
    """[(문장, 가게 또는 None)]. 문장이나 그 문장이 든 항목에 가게가 하나뿐일 때만 가게를 적는다."""
    names, out = _Names(names), []
    shop, depth, titled = None, -1, False
    for raw in clean(text).split("\n"):
        if not raw.strip():
            continue
        indent, line = len(raw) - len(raw.lstrip()), _plain(raw)
        found = names.find(line)
        table = raw.lstrip().startswith("|") or line.count(" | ") >= 2
        body = _LEAD.sub("", line)
        one = next(iter(found)) if len(found) == 1 else None
        if one and re.search(r"[가-힣]들$", body):  # "가나헤어 / 둘레의 다른 샵들"
            shop, depth, titled = None, -1, False
        elif raw.lstrip().startswith("#"):
            shop, depth, titled = one, -1, True
        elif one and not table and (_BULLET.match(raw) or len(body) < len(one) + 25):
            if not (titled and shop == one):
                shop, depth, titled = one, indent, False
        elif not found and shop and depth >= 0 and indent <= depth and not titled:
            shop = None
        for sentence in sentences(line):
            inside = names.find(sentence)
            if inside or found:
                here = inside or found
                out.append((sentence, next(iter(here)) if len(here) == 1 else None))
            else:
                out.append((sentence, shop))
    return out


def says_cheap(sentence, shop=None):
    """가게나 동네 미용실이 싸거나 적당하다고 한 문장인가."""
    if not any(kind == "value" for _, _, kind in spans(sentence)):
        return False
    return not _CRITERIA.search(sentence) and (bool(shop) or not _TIP.search(sentence))


def _aliases(shop):
    outer = re.sub(r"\s*\([^)]*\)", "", shop).strip()
    return {shop, outer, *re.findall(r"\(([^)]*)\)", shop)} - {""}


def tidy(sentence, shop):
    """앞머리의 글머리표, "특징:" 같은 꼬리표, 가게 이름표를 뗀다. 나머지 글자는 그대로 둔다."""
    text = _LEAD.sub("", sentence).strip()
    for name in sorted(_aliases(shop), key=len, reverse=True):
        rest = re.match(rf"{re.escape(name)}(?:\s*\([^)]*\))*\s*[:：—–-]\s*(.+)", text)
        if rest:
            text = rest[1]
            break
    return _TAG.sub("", text).strip()


def _others(text, shop):
    """이 가게 말고 다른 가게 이름처럼 보이는 말이 있는가."""
    for name in sorted(_aliases(shop), key=len, reverse=True):
        text = text.replace(name, " ")
    return any(not _GENERIC.match(m[0].strip()) for m in _SHOPLIKE.finditer(text))


def _person(text):
    return any(m[1] not in _ROLE for m in _PERSON.finditer(text))


def quotable(sentence, shop):
    """화면에 옮겨도 되는 문장이면 조각과 함께 돌려주고, 애매하면 None."""
    text = tidy(sentence, shop)
    if not SHORT <= len(text) <= LONG or not text.endswith((".", "요", "다", "!")):
        return None
    if (_UNFIT.search(text) or _DEAL.search(text) or _TIP.search(text) or _CRITERIA.search(text)
            or _person(text) or _others(text, shop) or re.search(r"[^\w\s가-힣.,·~()&/'\"“”‘’!:%+-]", text)):
        return None
    cut = pieces(text, _aliases(shop))
    words = [t for t, kind in cut if kind]
    left = "".join(t for t, kind in cut if not kind)
    # 자를 말이 너무 많으면 남는 말이 없다.
    if not 1 <= len(words) <= 5 or max(map(len, words)) > 14 or len(re.findall(r"[가-힣]", left)) < 6:
        return None
    if re.match(r"[가-힣]+:", text):
        return None
    return {"text": text, "pieces": cut}


def score(item):
    """자를 말이 둘 이상이거나 금액이 남는 문장, 값에 대한 말과 칭찬이 함께 있는 문장, 짧은 문장 순서다."""
    kinds = [kind for _, kind in item["pieces"] if kind]
    return (len(kinds) > 1 or bool(MONEY.search(item["text"])), len(set(kinds)) == 2, "value" in kinds, bool(MONEY.search(item["text"])),
            -abs(len(item["text"]) - 60))


def praise_pairs(sentence):
    """"꼼꼼한 상담"처럼 칭찬하는 말과 이름씨가 붙은 짝. 토씨는 뗀다."""
    found = set()
    for start, end, kind in spans(sentence):
        pair = _PAIR.match(sentence[start:end])
        if kind == "praise" and pair:
            found.add(f"{pair[1]} {pair[2]}")
    return found


def candidates(text, shops):
    """한 답에서 옮길 수 있는 문장들."""
    out, quotes = [], {}
    for name, quote in extract(text, shops):
        if quote["price"] < quotes.get(name, {"price": 10**9})["price"]:
            quotes[name] = quote
    for sentence, shop in units(text, shops):
        item = quotable(sentence, shop) if shop else None
        if item:
            out.append({**item, "shop": shop, "quote": quotes.get(shop)})
    return out


def choose(items, count=2):
    """가게와 AI 가 겹치지 않게 count 문장까지 고른다. 같은 점수면 늘 같은 것을 고르도록 글로 견준다."""
    items = sorted(items, key=lambda i: (score(i), i["text"]), reverse=True)
    kept = []
    for fresh in (True, False):
        for item in items:
            if len(kept) < count and all(item["shop"] != k["shop"] for k in kept) and (
                    not fresh or all(item["model"] != k["model"] for k in kept)):
                kept.append(item)
    return kept
