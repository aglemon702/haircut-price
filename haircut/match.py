"""GenRank 의 동네와 가게 이름을 착한가격업소 자료와 맞춘다. 애매하면 맞았다고 하지 않는다."""
import re
import unicodedata

SIDO = {
    "서울": "서울특별시", "부산": "부산광역시", "대구": "대구광역시", "인천": "인천광역시",
    "대전": "대전광역시", "울산": "울산광역시", "세종": "세종특별자치시", "경기": "경기도",
    "강원": "강원특별자치도", "충북": "충청북도", "충남": "충청남도", "전북": "전북특별자치도",
    "경북": "경상북도", "경남": "경상남도", "제주": "제주특별자치도",
    # 2026년 7월에 하나로 합쳐졌다. 옛 이름으로 와도 찾을 수 있게 둔다.
    "광주": "전남광주통합특별시", "전남": "전남광주통합특별시",
}
_LONG = {"충청북도": "충북", "충청남도": "충남", "전라북도": "전북", "전라남도": "전남",
         "경상북도": "경북", "경상남도": "경남"}
GWANGJU = {"동구", "서구", "남구", "북구", "광산구"}
# 2026년 7월 인천 행정구역 개편. 옛 구 하나가 새 구 여러 곳에 걸친다.
INCHEON = {"서구": {"서해구", "검단구"}, "동구": {"제물포구"}, "중구": {"제물포구", "영종구"}}


def short_sido(name):
    name = name.strip()
    if name in _LONG:
        return _LONG[name]
    if name == "전남광주통합특별시":
        return "전남광주"
    return name[:2]


def locate(region, by_id, stores):
    """동네에 드는 업소, 화면에 쓸 이름, 안내, 엄격하게 맞춰도 되는지를 돌려준다."""
    chain = [region]
    while chain[-1].get("parent_id") in by_id and len(chain) < 4:
        chain.append(by_id[chain[-1]["parent_id"]])
    names = {r["level"]: r["name_ko"].strip() for r in reversed(chain)}
    sido = short_sido(names.get("sido", region["name_ko"].split()[0]))
    full = "전남광주통합특별시" if sido == "전남광주" else SIDO.get(sido)
    inside = [s for s in stores if s["sido"] == full]
    if sido == "광주":
        inside = [s for s in inside if s["sigungu"] in GWANGJU]
    elif sido == "전남":
        inside = [s for s in inside if s["sigungu"] not in GWANGJU]
    result = {"sido": sido, "sido_full": full or region["name_ko"].strip(), "note": "", "strict": True}

    if region["level"] == "sido":
        return {**result, "label": f"{sido} 전체", "stores": inside, "strict": False}

    # "서울 마포구"처럼 앞에 시도가 붙어 오면 떼고, "성남시 분당구"는 시와 구로 나눈다.
    words = names.get("sigungu", region["name_ko"]).split()
    if len(words) > 1 and (words[0] in SIDO or words[0] in SIDO.values()):
        words = words[1:]
    sigungu, district = words[0], words[1] if len(words) > 1 else None
    if region["level"] == "district":
        district = region["name_ko"].split()[-1]
    targets = {sigungu}
    if sido == "인천" and sigungu in INCHEON:
        targets = INCHEON[sigungu]
        result["note"] = (f"2026년 7월 행정구역 개편 뒤의 {', '.join(sorted(targets))} 자료를 "
                          "함께 보여 줍니다.")
        result["strict"] = False
    inside = [s for s in inside if s["sigungu"] in targets]
    if not district:
        return {**result, "label": sigungu, "stores": inside}

    exact = [s for s in inside if district in re.split(r"[\s(),]+", s["address"])]
    if exact:
        inside = exact
    elif inside:
        result["note"] = f"{district}만 따로 나눈 가격 자료가 없어 {sigungu} 전체를 보여 줍니다."
        result["strict"] = False
    return {**result, "label": f"{sigungu} {district}", "stores": inside}


_GENERIC = re.compile(r"미용실|미장원|헤어샵|헤어숍|헤어살롱|헤어|살롱|hair|salon|shop|샵|숍")


def normalize(name):
    name = unicodedata.normalize("NFKC", name).lower()
    return re.sub(r"[^0-9a-z가-힣]", "", name)


def core(name):
    return _GENERIC.sub("", normalize(name))


def match(name, stores, strict=True):
    """("same", 업소) / ("unsure", None) / ("none", None)."""
    wanted, wanted_core = normalize(name), core(name)
    same = [s for s in stores if normalize(s["name"]) == wanted]
    if same:
        # 이름이 같은 집이 둘이거나, 이름이 흔한 말뿐이면 같은 집이라고 하지 않는다.
        sure = strict and len(same) == 1 and len(wanted_core) >= 2
        return ("same", same[0]) if sure else ("unsure", None)
    if len(wanted_core) >= 2:
        for store in stores:
            other = core(store["name"])
            if len(other) < 2:
                continue
            small, large = sorted((wanted_core, other), key=len)
            if small == large or (len(small) >= 3 and large.startswith(small)):
                return "unsure", None
    return "none", None
