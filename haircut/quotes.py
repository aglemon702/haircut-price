"""AI 답 원문에서 커트 가격을 뽑는다.

아는 모양일 때만 받아들인다. 가격 바로 앞의 말이 "남성 커트는"처럼 허용한 낱말로만 되어 있고,
그 문단이 어느 가게 이야기인지 분명하고, 할인 이야기가 없을 때만 값을 쓴다. 나머지는 버린다.
"""
import re

LOW, HIGH = 5000, 150000

_NUMBER = r"(?:\d+(?:\.\d+)?\s*만(?:\s*(?:\d\s*천|\d{1,2},?\d{3}|\d{3}(?!\d)))?|\d{1,3}(?:,\d{3})+|\d{4,6})"
_PRICE = re.compile(
    rf"(?P<low>{_NUMBER})\s*(?:원\s*)?(?:(?:~|-|–|∼|에서|부터)\s*(?P<high>{_NUMBER})\s*)?원(?P<tail>[^\s,.)|·/]*)")
# 가격 앞에 올 수 있는 말. 하나라도 다른 말이 섞이면 버린다.
_WHO = r"(?:남성|여성|남자|여자|남녀|남여|성인|일반|기본|디자인|디자이너|스타일리스트|헤어|맨즈|정가|등록가)"
_LABEL = re.compile(
    rf"^[·/\s]*(?:커트는\s+)?(?:{_WHO}[\s·/,&와과]*)*(?:커트|컷트|컷)\s*(?:\((?:남성|여성|남|여|성인|기본|남녀)\))?\s*"
    r"(?:기본\s*)?(?:가격|비용|요금|메뉴|정가|등록가)?\s*(?:은|는|이|가|도)?\s*[:：]?\s*"
    r"(?:각각|모두|약|기준|기본|정가|등록가)?\s*$")
# 문단에 이런 말이 있으면 평소 가격이 아닐 수 있어 문단째 버린다.
_DEAL = re.compile(
    r"첫\s*방문|첫\s*예약|첫\s*고객|신규|재방문|할인|이벤트|특가|쿠폰|프로모션|혜택|오픈\s*기념|행사|회원가|회원권|정액권"
    r"|체험가|세일|(?:예약|결제)\s*시|현금|이전\s*가격|예전\s*가격|인턴|연습|모델")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_LEAD = re.compile(
    r"^(?:그리고|또는|또|및|이고|이며|기준|기준으로|메뉴는|메뉴에|표시된|안내된|공개된|공개|가격은|가격이|가격|요금은|대표|"
    r"메뉴|시술|예약|페이지에|페이지에는|정보상|소개에는|당근|네이버|현재)\s+")


def amount(text):
    text = re.sub(r"[\s,]", "", text)
    if "만" not in text:
        return int(text)
    head, tail = text.split("만")
    rest = int(tail[:-1]) * 1000 if tail.endswith("천") else int(tail or 0)
    return round(float(head) * 10000) + rest


def _plain(line):
    return re.sub(r"[*_`]+", "", _LINK.sub(r"\1", line)).strip()


def _aliases(name):
    inner = re.findall(r"\(([^)]*)\)", name)
    outer = re.sub(r"\s*\([^)]*\)", "", name).strip()
    # "가게 이름 (미용실)"의 괄호는 업종이라 별칭이 아니다. 별칭으로 보면 "미용실"이 나올 때마다 이 가게가 된다.
    inner = [a for a in inner if not re.fullmatch(r"(?:헤어|미용실|살롱|샵|숍|바버|네일|\s)+", a)]
    return {a.strip() for a in (name, outer, *inner) if len(a.strip()) >= 2}


class _Names:
    def __init__(self, names):
        owners = {}
        for name in names:
            for alias in _aliases(name):
                owners.setdefault(re.sub(r"\s+", "", alias).lower(), set()).add(name)
        # 두 가게가 함께 쓰는 별칭은 누구인지 알 수 없어 뺀다. 이름이 통째로 같으면 그 가게다.
        full = {re.sub(r"\s+", "", n).lower(): n for n in names}
        self.owner = {k: full.get(k) or next(iter(v)) for k, v in owners.items() if k in full or len(v) == 1}
        self.known = sorted(owners, key=len, reverse=True)

    def find(self, text):
        """글에 나온 가게들. 긴 이름부터 찾아 "가나헤어 역삼점" 안의 "가나헤어"를 세지 않는다."""
        text, found = re.sub(r"\s+", "", text).lower(), set()
        for key in self.known:
            if key in text:
                found.add(self.owner.get(key))
                text = text.replace(key, "\0")
        return found

    def exact(self, text):
        return self.owner.get(re.sub(r"\s+", "", text).lower())


def _label(text):
    """가격 앞 글에서 마지막 마디만 남긴다. 숫자 안의 쉼표에서는 끊지 않는다."""
    part = re.split(r"[.!?;|()]\s*|,\s+|[—–]\s*|:\s+(?=\S)|(?<=[고며요서데면])\s+|\n", text)
    # 끝이 "커트: " 이면 마지막 조각이 비므로 앞 조각을 쓴다.
    while len(part) > 1 and not part[-1].strip():
        part.pop()
    label = part[-1].strip()
    while _LEAD.match(label):
        label = _LEAD.sub("", label, count=1)
    return label


def _prices(text):
    end = 0
    for m in _PRICE.finditer(text):
        label, end = _label(text[end:m.start()]), m.end()
        if not _LABEL.match(label):
            continue
        after = text[m.end():m.end() + 12]
        # "1만 원대"는 값이 아니고, "커트 2만 원 할인"은 깎아 주는 돈이다.
        if m["tail"].startswith("대") or re.match(r"\s*(?:추가|차이|이상\s*추가|상당)", after):
            continue
        value = amount(m["low"])
        # 천 원 단위가 아닌 값은 할인율을 곱하거나 세금을 더한 값일 때가 많다. 답에 할인이라는
        # 말이 없어도 버린다.
        if LOW <= value <= HIGH and value % 1000 == 0:
            name = re.search(r"([가-힣·/,&\s]*(?:커트|컷트|컷))(?!.*(?:커트|컷))", label)[1]
            name = re.sub(r"^커트는\s+", "", name.strip(" ·/,"))
            yield {"price": value, "name": name, "from": bool(m["high"]) or "부터" in m["tail"]}


def _table(rows, names):
    """첫 줄이나 첫 칸이 가게 이름인 가격 비교표를 읽는다."""
    head, out = rows[0], []
    shops = [names.exact(c) for c in head]
    for row in rows[1:]:
        if len(row) != len(head) or _DEAL.search(" ".join(row)):
            continue
        for i, cell in enumerate(row[1:], 1):
            shop, label = (shops[i], row[0]) if shops[i] else (names.exact(row[0]), head[i])
            if shop and _LABEL.match(label) and _PRICE.fullmatch(cell):
                out += [(shop, q) for q in _prices(f"{label} {cell}")]
    return out


def extract(text, names):
    """[(가게 이름, {"price", "name", "from"})] 를 돌려준다."""
    names, out, deals = _Names(names), [], set()
    lines = (text or "").split("\n")
    shop, held, i = None, False, 0  # held: 제목으로 정한 가게라 빈 줄을 건너도 이어진다.
    while i < len(lines):
        raw = lines[i].strip()
        if raw.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [_plain(c) for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            if len(rows) > 1 and not _DEAL.search(" ".join(rows[0])):
                out += _table(rows, names)
            continue
        i += 1
        if not raw:
            shop = shop if held else None
            continue
        line = _plain(raw)
        found = names.find(line)
        heading = raw.startswith("#") or bool(re.fullmatch(r"[-*]?\s*\[[^\]]+\]\([^)]*\)", raw))
        if heading:
            shop, held = (next(iter(found)) if len(found) == 1 else None), True
            continue
        if len(found) > 1:
            shop, held = None, False
            continue
        if found:
            named = next(iter(found))
            held = held and named == shop
            shop = named
        elif re.match(r"(?:[-*•]|\d+\.)\s", raw) and not held:
            shop = None  # 이름을 못 알아본 새 항목이다.
        if not shop:
            continue
        if _DEAL.search(line):
            deals |= {(shop, amount(m["low"])) for m in _PRICE.finditer(line)}
        else:
            out += [(shop, q) for q in _prices(line)]
    # 본문에서 할인가라고 한 값이 비교표에는 그냥 "커트"로 다시 나오는 일이 있다.
    return [(shop, q) for shop, q in out if (shop, q["price"]) not in deals]
