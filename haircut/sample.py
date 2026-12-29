"""키 없이 화면을 만들어 보기 위한 가짜 GenRank 응답.

응답 모양은 API 문서를 따르고, 가게 이름은 모두 지어낸 것이다. 실제 업소가 AI 에게
불렸다는 오해를 막으려고 이름마다 "예시"를 넣는다.
"""
import json
import random
import uuid

LEAF = "sample-hair-salon"
WEEK = "2026-12-20"
MODELS = [f"예시 AI {letter}" for letter in "가나다라마바"]
WORDS = ["구름", "나무", "바다", "달빛", "봄날", "소리", "노을", "마루", "하루", "이슬", "모퉁이", "종이"]
SHAPES = ["예시 {}헤어", "예시 {}미용실", "예시 헤어{}"]

SAYINGS = ["커트는 {},000원입니다.",
           "역 앞 2층에 있으며 합리적인 가격에 꼼꼼한 상담을 받을 수 있는 예약제 미용실입니다.",
           "시장 옆 골목에 있고 가성비가 좋으면서도 친절한 서비스로 인기가 많습니다.",
           "커트는 {},000원이고 정찰제로 운영하며 깔끔한 시술로 만족도가 높습니다."]

SIDO = [("seoul", "서울특별시"), ("busan", "부산광역시"), ("daegu", "대구광역시"),
        ("incheon", "인천광역시"), ("gwangju", "광주광역시"), ("daejeon", "대전광역시"),
        ("ulsan", "울산광역시"), ("gyeonggi", "경기도"), ("gangwon", "강원특별자치도"),
        ("chungbuk", "충청북도"), ("chungnam", "충청남도"), ("jeonbuk", "전북특별자치도"),
        ("jeonnam", "전라남도"), ("gyeongbuk", "경상북도"), ("gyeongnam", "경상남도"),
        ("jeju", "제주특별자치도"), ("sejong", "세종특별자치시")]
SIGUNGU = {
    "seoul": "gangnam 강남구 gangdong 강동구 gangbuk 강북구 gangseo 강서구 gwanak 관악구 "
             "gwangjin 광진구 guro 구로구 geumcheon 금천구 nowon 노원구 dobong 도봉구 "
             "dongdaemun 동대문구 dongjak 동작구 mapo 마포구 seodaemun 서대문구 seocho 서초구 "
             "seongdong 성동구 seongbuk 성북구 songpa 송파구 yangcheon 양천구 yeongdeungpo 영등포구 "
             "yongsan 용산구 eunpyeong 은평구 jongno 종로구 jung 중구 jungnang 중랑구",
    "busan": "haeundae 해운대구 dongnae 동래구 saha 사하구 busanjin 부산진구 suyeong 수영구 buk 북구",
    "daegu": "dalseo 달서구 suseong 수성구 dong 동구",
    "incheon": "bupyeong 부평구 namdong 남동구 seo 서구 yeonsu 연수구",
    "gwangju": "buk 북구 gwangsan 광산구 nam 남구",
    "daejeon": "seo 서구 jung 중구 yuseong 유성구",
    "ulsan": "nam 남구",
    "gyeonggi": "hwaseong 화성시 suwon 수원시 seongnam 성남시 yongin 용인시 goyang 고양시 "
                "paju 파주시 gimpo 김포시 ansan 안산시 bucheon 부천시 hanam 하남시",
    "gangwon": "chuncheon 춘천시 gangneung 강릉시 wonju 원주시",
    "chungbuk": "cheongju 청주시", "chungnam": "cheonan 천안시 asan 아산시",
    "jeonbuk": "jeonju 전주시 gunsan 군산시", "jeonnam": "yeosu 여수시 suncheon 순천시",
    "gyeongbuk": "pohang 포항시 gumi 구미시", "gyeongnam": "changwon 창원시 jinju 진주시 gimhae 김해시",
    "jeju": "jeju-si 제주시",
}
FAILED = "seoul-yongsan"  # 받지 못한 동네의 안내 화면을 보려고 하나를 비워 둔다.


ALIASES = {"seoul-mapo": ["홍대", "합정"], "gyeonggi-bundang": ["판교", "서현"], "busan-busanjin": ["서면"]}


def _region(slug, level, name, parent, measured):
    return {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"sample/{slug}")), "slug": slug,
            "level": level, "parent_id": parent, "name_ko": name, "name_en": slug,
            "name_ja": None, "aliases": ALIASES.get(slug, []),
            "leaves": [{"key": LEAF, "published": True, "weeks_measured": 4}] if measured else []}


def regions():
    out = []
    for slug, name in SIDO:
        sido = _region(slug, "sido", name, None, slug == "sejong")
        out.append(sido)
        words = SIGUNGU.get(slug, "").split()
        for part, label in zip(words[::2], words[1::2]):
            out.append(_region(f"{slug}-{part}", "sigungu", label, sido["id"], True))
            if part == "seongnam":
                out.append(_region("gyeonggi-bundang", "district", "분당구", out[-1]["id"], True))
    return out


def results(slug):
    rng = random.Random(slug)
    names = [rng.choice(SHAPES).format(w) for w in rng.sample(WORDS, 9)]
    shops = [{"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"sample/{slug}/{n}")),
              "slug": f"sample-{i}", "name": n} for i, n in enumerate(names)]
    responses = []
    for i in range(len(MODELS)):
        picked = [s for j, s in enumerate(shops) if rng.random() < 0.85 - j * 0.08]
        responses.append({
            "model_id": f"sample/{i}", "measured_at": f"{WEEK}T03:00:00Z", "week_start": WEEK,
            "route": "direct", "search_location": None, "response_text": "\n".join(
                f"- **{s['name']}**: " + rng.choice(SAYINGS).format(rng.randrange(12, 36))
                for s in picked if rng.random() < 0.5),
            "entities": [{**s, "rank": k, "role": "answer"} for k, s in enumerate(picked, 1)],
            "citations": [], "status": "ok"})
    return {
        "question": {"id": slug, "slug": f"{LEAF}--{slug}", "text": "예시 질문",
                     "status": "active", "replaced_by": None, "region_id": slug,
                     "intent": None, "topic": None, "categories": [LEAF]},
        "week_start": WEEK, "methodology_version": "sample",
        "models": [{"model_id": f"sample/{i}", "name": n, "provider": "sample", "weight": 1,
                    "web_search": True, "collection": "api"} for i, n in enumerate(MODELS)],
        "responses": responses,
        "cells_4w": {"from_week": WEEK, "to_week": WEEK, "cells": []},
        "entities": shops, "meta": {}}


def transport(path, params):
    def reply(status, body):
        return status, {}, json.dumps(body, ensure_ascii=False).encode()

    if path == "/regions":
        return reply(200, {"meta": {}, "regions": regions()})
    if path == "/categories":
        return reply(200, {"meta": {}, "total": 1, "categories": [
            {"key": LEAF, "name_ko": "미용실", "match": {"kind": "exact", "score": 1}}]})
    slug = path.removeprefix(f"/questions/{LEAF}--").removesuffix("/results")
    if slug == FAILED:
        return reply(404, {"error": "sample", "code": "NOT_FOUND"})
    return reply(200, results(slug))
