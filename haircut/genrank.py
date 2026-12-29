"""GenRank API v2 에서 동네별 미용실 질문의 답을 받는다.

문서: https://www.genrank.com/api/v2/docs.md
키는 환경 변수 GENRANK_API_KEY 로만 받고, 출력이나 파일에 적지 않는다.
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import talk
from .quotes import extract

BASE = "https://www.genrank.com/api/v2"
MAX_FAILED_SHARE = 0.2

# 답에 함께 나온 예약, 지도, 메신저 서비스가 가게로 잡혀 온다.
NOT_SHOPS = {"네이버", "네이버 예약", "네이버 지도", "네이버 톡톡", "네이버페이", "카카오맵",
             "카카오채널", "카카오톡", "카카오헤어샵", "구글 지도", "인스타그램", "당근", "당근마켓", "틱톡"}
_PRICE = re.compile(r"\d[\d,]*\s*(?:만\s*(?:[\d,]+\s*천?\s*)?)?원")


def shop_key(name):
    """같은 동네에서 "가게"와 "가게 (SHOP)"를 하나로 본다. 지점을 적은 괄호는 남긴다."""
    short = re.sub(r"\s*\((?![^)]*점)[^)]*\)", "", name).strip()
    return re.sub(r"\s+", "", short or name).lower()


class ApiError(RuntimeError):
    def __init__(self, status, code, message):
        super().__init__(f"{status} {code}: {message}")
        self.status, self.code = status, code


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """다른 주소로 넘어가며 키가 새지 않게 리디렉션을 따라가지 않는다."""

    def redirect_request(self, *args, **kwargs):
        return None


def http_transport(key):
    opener = urllib.request.build_opener(_NoRedirect)

    def send(path, params):
        url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
        request = urllib.request.Request(url, headers={
            "Authorization": f"Bearer {key}", "Accept": "application/json",
            "User-Agent": "haircut-price/1.0"})
        try:
            with opener.open(request, timeout=40) as response:
                return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as error:
            with error:
                return error.code, dict(error.headers), error.read()
        except OSError as error:
            body = json.dumps({"error": type(error).__name__, "code": "NETWORK"}).encode()
            return 503, {}, body

    return send


def cached_transport(send, folder):
    """성공한 응답을 폴더에 남겨 같은 요청을 다시 보내지 않는다. 키는 적지 않는다."""

    def cached(path, params):
        name = re.sub(r"[^0-9A-Za-z가-힣._-]+", "_", path.strip("/") + "_" + urllib.parse.unquote(
            urllib.parse.urlencode(sorted(params.items()))))
        target = folder / f"{name}.json"
        if target.exists():
            return 200, {"X-Local-Copy": "1"}, target.read_bytes()
        status, headers, body = send(path, params)
        if status == 200:
            folder.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        return status, headers, body

    return cached


class Client:
    def __init__(self, transport, per_minute=10, sleep=time.sleep, tries=4):
        self.transport, self.sleep, self.tries = transport, sleep, tries
        self.pause = 60 / per_minute + 0.5 if per_minute else 0
        self.calls = 0  # 서버에 보낸 요청 수. 저장본을 읽은 것은 세지 않는다.

    def get(self, path, **params):
        params = {"language": "ko", **params}
        for attempt in range(1, self.tries + 1):
            status, headers, raw = self.transport(path, params)
            if "X-Local-Copy" not in headers:
                self.calls += 1
                if self.pause:
                    self.sleep(self.pause)
            try:
                body = json.loads(raw)
            except ValueError:
                body = {}
            if status == 200 and isinstance(body, dict) and body:
                return body
            code = body.get("code", "BAD_RESPONSE")
            error = ApiError(status, code, body.get("error", ""))
            # 하루나 한 달 한도를 다 쓰면 자정까지 풀리지 않으므로 기다리지 않는다.
            retry = code == "RATE_LIMITED" or status >= 500
            if not retry or attempt == self.tries:
                raise error
            lower = {k.lower(): v for k, v in headers.items()}
            wait = lower.get("retry-after", "")
            self.sleep(min(int(wait) if wait.isdigit() else 5 * attempt, 90))


def find_leaf(client, regions, wanted=None):
    """지역별로 측정하는 미용실 분류의 key 를 찾는다."""
    measured = {leaf["key"] for r in regions for leaf in r.get("leaves") or []}
    if wanted:
        if wanted not in measured:
            raise LookupError(f"GENRANK_LEAF={wanted} 는 지역별로 측정하는 분류가 아닙니다.")
        return wanted
    found = client.get("/categories", q="미용실", limit=50).get("categories", [])
    usable = [c for c in found if c["key"] in measured]
    exact = [c for c in usable if (c.get("match") or {}).get("kind") == "exact"]
    picks = exact or [c for c in usable if "미용실" in (c.get("name_ko") or "")] or usable
    if len(picks) != 1:
        names = ", ".join(f"{c['key']}({c.get('name_ko')})" for c in picks) or "없음"
        raise LookupError(f"미용실 분류를 하나로 정하지 못했습니다. GENRANK_LEAF 로 고르세요. 후보: {names}")
    return picks[0]["key"]


def summarize(body):
    """답 원문과 순위는 버리고, 누가 어떤 가게를 불렀는지, 커트 가격, 화면에 옮길 두 문장, 센 값만 남긴다."""
    question = body.get("question") or {}
    names = {m["model_id"]: m.get("name") or m["model_id"] for m in body.get("models") or []}
    answered, priced, called = set(), set(), {}
    for response in body.get("responses") or []:
        if response.get("status") != "ok":
            continue
        answered.add(response["model_id"])
        if _PRICE.search(response.get("response_text") or ""):
            priced.add(response["model_id"])
        for entity in response.get("entities") or []:
            if entity["name"].strip() in NOT_SHOPS:
                continue
            shop = called.setdefault(shop_key(entity["name"]), {
                "id": entity["id"], "slug": entity.get("slug"), "name": entity["name"], "models": set()})
            shop["models"].add(response["model_id"])
        listed = [e["name"] for e in response.get("entities") or []]
        for name, quote in extract(response.get("response_text"), listed):
            shop = called.get(shop_key(name))
            # 가격이 여럿이면 공개 자료와 같은 기준으로 가장 싼 것을 쓴다.
            if shop and quote["price"] < shop.get("quote", {"price": 10**9})["price"]:
                shop["quote"] = {**quote, "model": names.get(response["model_id"], response["model_id"])}
    said = read_answers(body, names)
    shops = [{**s, "models": sorted(names.get(m, m) for m in s["models"])} for s in called.values()]
    shops.sort(key=lambda s: (-len(s["models"]), s["name"]))
    return {"week": body.get("week_start"), "answered": len(answered),
            "priced": len(priced), "shops": shops, "question": question.get("text") or "", **said}


def read_answers(body, names):
    """답마다 값과 칭찬을 어떻게 말했는지 센다. 화면에 옮길 문장은 두 개까지만 남긴다."""
    answers, praise, found = [], {}, []
    for response in body.get("responses") or []:
        if response.get("status") != "ok":
            continue
        text, model = response.get("response_text") or "", names.get(response["model_id"], response["model_id"])
        listed = [e for e in response.get("entities") or [] if e["name"].strip() not in NOT_SHOPS]
        shops = [e["name"] for e in listed]
        slugs = {e["name"]: e.get("slug") for e in listed}
        said = talk.units(text, shops)
        answers.append({"model": model, "money": bool(talk.MONEY.search(talk.clean(text))),
                        "cheap": any(talk.says_cheap(s, shop) for s, shop in said)})
        for sentence, shop in said:
            for pair in talk.praise_pairs(sentence) if shop else ():
                praise.setdefault(pair, set()).add(shop_key(shop))
        found += [{**item, "model": model, "slug": slugs[item["shop"]]}
                  for item in talk.candidates(text, shops)]
    return {"answers": answers, "praise": {k: sorted(v) for k, v in sorted(praise.items())},
            "sentences": talk.choose(found)}


def collect(client, mode, leaf=None, log=print):
    regions = client.get("/regions")["regions"]
    leaf = find_leaf(client, regions, leaf)
    places, failed, measured = [], 0, 0
    for region in regions:
        place = {k: region.get(k) for k in ("id", "slug", "level", "parent_id", "name_ko")}
        place["aliases"] = region.get("aliases") or []
        # GenRank 공개 사이트에 보이는 짝만 쓴다.
        place["measured"] = any(
            x["key"] == leaf and x.get("published") for x in region.get("leaves") or [])
        if place["measured"]:
            measured += 1
            try:
                body = client.get(f"/questions/{leaf}--{region['slug']}/results")
                place.update(summarize(body), status="ok")
            except ApiError as error:
                if error.status in (401, 403) or error.code == "QUOTA_EXCEEDED":
                    raise
                failed += 1
                place["status"] = "failed"
                log(f"받지 못함: {region['slug']} ({error.code})")
        places.append(place)
    if not measured:
        raise LookupError("미용실을 측정한 동네가 없습니다.")
    if failed / measured > MAX_FAILED_SHARE:
        raise RuntimeError(f"{measured}곳 중 {failed}곳을 받지 못해 멈춥니다.")
    return {"mode": mode, "leaf": leaf, "regions": places}
