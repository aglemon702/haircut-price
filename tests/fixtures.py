"""시험용 자료. 가게와 주소는 모두 지어낸 것이다."""
import json

LEAF = "hair"
WEEK = "2026-12-20"

CSV = """시도,시군,업종,업소명,주소,연락처,메뉴1,가격1,메뉴2,가격2,메뉴3,가격3,메뉴4,가격4
서울특별시,가람구,미용업,별빛 미용실,서울특별시 가람구 별빛로 1,연락처제거시험,커트,"12,000 ",파마,35000,학생커트,8000,,
서울특별시,가람구,미용업,쌍둥이헤어,서울특별시 가람구 별빛로 2,,커트,9000,,,,,,
서울특별시,가람구,미용업,쌍둥이헤어,서울특별시 가람구 별빛로 3,,커트,10000,,,,,,
서울특별시,가람구,미용업,<b>꺾쇠</b>헤어,서울특별시 가람구 별빛로 4,,커트(여),20000,염색,0,,,,
서울특별시,가람구,한식,별빛식당,서울특별시 가람구 별빛로 5,,국밥,8000,,,,,,
서울특별시,나루구,미용업,손톱가게,서울특별시 나루구 강변로 1,,손젤,30000,,,,,,
경기도,다솜시,미용업,윗마을헤어,경기도 다솜시 윗마을구 언덕길 1 (솔동),,커트,11000,,,,,,
경기도,다솜시,미용업,아랫마을헤어,경기도 다솜시 아랫마을구 언덕길 2,,커트,13000,,,,,,
"""


def region(rid, slug, level, name, parent=None, published=True):
    return {"id": rid, "slug": slug, "level": level, "name_ko": name, "parent_id": parent,
            "name_en": slug, "name_ja": None, "aliases": [],
            "leaves": [{"key": LEAF, "published": published, "weeks_measured": 3}]}


REGIONS = [
    region("s", "seoul", "sido", "서울특별시"),
    region("g", "garam", "sigungu", "가람구", "s"),
    region("n", "naru", "sigungu", "나루구", "s"),
    region("h", "hidden", "sigungu", "숨은구", "s", published=False),
    {**region("k", "gyeonggi", "sido", "경기도"), "leaves": []},
    region("d", "dasom-wit", "district", "윗마을구", "dc"),
    {**region("dc", "dasom", "sigungu", "다솜시", "k"), "leaves": []},
]

CALLED = {
    "garam": [["별빛미용실", "쌍둥이헤어"], ["별빛미용실", "처음보는헤어"], ["<img src=x>"]],
    "naru": [[], [], []],
    "seoul": [["별빛미용실"], [], []],
    "dasom-wit": [["윗마을 헤어"], [], []],
}


SAID = {("garam", 0): "원문의 첫머리.\n- 별빛미용실: 시장 <앞>에 있습니다. 시장 앞에 있고 합리적인 가격에 꼼꼼한 상담을 하는 예약제 미용실입니다.\n"
                      "- 쌍둥이헤어: 골목 안에 있고 커트는 12,000원이며 친절한 서비스로 유명합니다."}


def results(slug):
    responses = [{
        "model_id": f"p/{i}", "measured_at": f"{WEEK}T01:00:00Z", "week_start": WEEK,
        "route": "direct", "search_location": None, "response_text": SAID.get((slug, i), "원문은 저장하지 않는다"),
        "entities": [{"id": f"{slug}:{n}", "slug": f"{n.replace(' ', '-')}-{slug}", "name": n, "rank": r, "role": "answer"}
                     for r, n in enumerate(names, 1)],
        "citations": [], "status": "ok"} for i, names in enumerate(CALLED[slug])]
    responses.append({**responses[0], "model_id": "p/9", "status": "failed"})
    return {"question": {"id": slug, "slug": f"{LEAF}--{slug}", "text": f"{slug} 미용실 추천해 줘"}, "week_start": WEEK,
            "methodology_version": "7.1",
            "models": [{"model_id": f"p/{i}", "name": f"모델{i}"} for i in range(3)],
            "responses": responses, "cells_4w": {}, "entities": [], "meta": {}}


class FakeApi:
    """경로마다 정해 둔 응답을 차례로 준다. 마지막 응답은 계속 되풀이한다."""

    def __init__(self, **special):
        self.special, self.seen = special, []

    def __call__(self, path, params):
        self.seen.append((path, params))
        queue = self.special.get(path.strip("/").split("/")[0])
        slug = path.split("--")[-1].split("/")[0]
        queue = self.special.get(slug.replace("-", "_"), queue)
        if queue:
            status, headers, body = queue.pop(0) if len(queue) > 1 else queue[0]
            if body is not None:
                return status, headers, json.dumps(body).encode()
        if path == "/regions":
            body = {"meta": {}, "regions": REGIONS}
        elif path == "/categories":
            body = {"meta": {}, "total": 2, "categories": [
                {"key": LEAF, "name_ko": "미용실", "match": {"kind": "exact", "score": 1}},
                {"key": "hair-national", "name_ko": "미용실 체인", "match": {"kind": "name", "score": 1}}]}
        else:
            body = results(slug)
        return 200, {}, json.dumps(body, ensure_ascii=False).encode()
