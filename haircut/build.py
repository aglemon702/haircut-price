"""받아 둔 자료로 dist/ 에 정적 사이트를 만든다."""
import hashlib
import json
import re
import shutil
from collections import Counter
from pathlib import Path
from statistics import median

from . import geo, og, render
from .match import locate, match
from .menus import KINDS, cheapest, classify

ROOT = Path(__file__).resolve().parent.parent
ORDER = {"sigungu": 0, "district": 1, "sido": 2}


def prepare_store(store):
    prices = {kind: cheapest(store["menus"], kind) for kind in KINDS}
    menus = [{**m, "kind": classify(m["name"])[0]} for m in store["menus"] if m["price"]]
    return {**store, "menus": menus, "prices": prices}


def cuts(stores):
    return [s["prices"]["cut"]["price"] for s in stores if s["prices"]["cut"]]


def prepare_places(genrank, goodprice):
    towns = geo.group(goodprice["stores"])
    by_id = {r["id"]: r for r in genrank["regions"]}
    places = []
    for region in genrank["regions"]:
        if not region["measured"]:
            continue
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", region["slug"]):
            raise ValueError(f"주소로 쓸 수 없는 동네 slug: {region['slug']!r}")
        place = {**locate(region, by_id, goodprice["stores"]), "level": region["level"]}
        shops = []
        for shop in region.get("shops") or []:
            state, store = match(shop["name"], place["stores"], place["strict"])
            shops.append({**shop, "state": state,
                          "store": prepare_store(store) if store else None})
        same = {(s["store"]["name"], s["store"]["address"]) for s in shops if s["store"]}
        stores = [prepare_store(s) for s in place["stores"]]
        stores = [{**s, "called": (s["name"], s["address"]) in same}
                  for s in stores if any(s["prices"].values())]
        stores.sort(key=lambda s: ((s["prices"]["cut"] or {"price": 10**9})["price"], s["name"]))
        places.append({
            **place, "slug": region["slug"],
            "status": region["status"], "week": region.get("week"),
            "answered": region.get("answered", 0),
            "priced": region.get("priced", 0), "shops": shops,
            "compared": len(place["stores"]), "stores": stores,
            "aliases": region.get("aliases") or [],
            "near": [{**town, "stores": [prepare_store(s) for s in town["stores"]]}
                     for town in geo.nearby(place, towns)]})
    places.sort(key=lambda p: (p["sido"], ORDER[p["level"]], p["label"]))
    return places


def find_overlap(places):
    """AI 가 부른 가게 가운데 가격이 공개된 곳의 수. 겹쳐 세지 않게 시군구만 센다."""
    states = {}
    for place in places:
        if place["level"] == "sigungu" and place["status"] == "ok" and place["compared"]:
            for shop in place["shops"]:
                states[shop["id"]] = shop["state"]
    counts = Counter(states.values())
    return {"total": len(states), "same": counts["same"], "unsure": counts["unsure"]}


def compare_cuts(places, least=3):
    """같은 동네 안에서 AI 답의 커트값과 공개 커트값의 가운데 값을 견준다.

    두 가격이 모두 least 곳 이상 있는 시군구만 쓴다. 동네마다 가격 수가 크게 달라, 한데 섞지 않고
    동네별 가운데 값을 낸 뒤 그 가운데 값을 고른다.
    """
    pairs = []
    for place in places:
        said = [s["quote"]["price"] for s in place["shops"] if s.get("quote")]
        public = cuts(place["stores"])
        if place["level"] == "sigungu" and min(len(said), len(public)) >= least:
            pairs.append((median(said), median(public)))
    if not pairs:
        return None
    said, public = (median(side) for side in zip(*pairs))
    higher = sum(a > b for a, b in pairs)
    return {"places": len(pairs), "higher": higher, "said": said, "public": public,
            # 열 동네는 있어야 하고, 열에 아홉이 같은 쪽이며, 차이가 넷에 하나는 되어야 말한다.
            "clear": len(pairs) >= 10 and higher >= 0.9 * len(pairs) and said >= 1.25 * public}


def price_text(cost):
    if not cost or not cost["clear"]:
        return ""
    return (f"같은 동네끼리 견주면, 커트값의 가운데 값은 AI 답이 {round(cost['said'], -2):,.0f}원, "
            f"착한가격업소가 {round(cost['public'], -2):,.0f}원입니다.")


def finding_text(overlap):
    total, same = overlap["total"], overlap["same"]
    if not total:
        return ""
    head = (f"AI가 부른 동네 미용실 {total:,}곳 가운데, "
            "정부가 가격을 공개한 착한가격업소와 이름이 같은 곳은")
    return f"{head} {same:,}곳입니다." if same else f"{head} 한 곳도 없습니다."


def choose_home(places):
    """첫 화면에 먼저 펼칠 동네: AI 답과 공개 자료 양쪽에 가격이 많은 서울의 구."""
    ready = [p for p in places if p["level"] == "sigungu" and p["status"] == "ok" and p["stores"]]
    ready = ready or [p for p in places if p["stores"]] or places
    return max(ready, key=lambda p: (
        p["sido"] == "서울", min(sum("quote" in s for s in p["shops"]), len(cuts(p["stores"]))),
        len(p["stores"]), p["slug"]))


def copy_static(target):
    """파일 주소에 내용의 해시를 붙여, 새 HTML 이 브라우저에 남은 옛 스크립트와 섞이지 않게 한다."""
    shutil.copytree(ROOT / "static", target)
    names = ("app.js", "lib.js", "style.css")
    version = hashlib.sha256(b"".join((target / n).read_bytes() for n in names)).hexdigest()[:10]
    app = target / "app.js"
    app.write_text(app.read_text(encoding="utf-8").replace('"./lib.js"', f'"./lib.js?v={version}"'),
                   encoding="utf-8")
    return version


def build(genrank, goodprice, out, site_url, log=print):
    sample = genrank["mode"] != "live"
    places = prepare_places(genrank, goodprice)
    overlap, cost = find_overlap(places), compare_cuts(places)
    quotes = Counter(s["quote"]["model"] for p in places for s in p["shops"] if s.get("quote"))
    site = {
        "url": site_url.rstrip("/"), "sample": sample, "as_of": goodprice["as_of"],
        "places": places, "overlap": overlap,
        "cost": cost, "quotes": quotes,
        "finding": "" if sample else price_text(cost) or finding_text(overlap),
        "priced_finding": bool(not sample and price_text(cost)),
    }
    if out.exists():
        shutil.rmtree(out)
    site["version"] = copy_static(out / "static")

    def write(path, text):
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    write("index.html", render.page(site, choose_home(places), home=True))
    for place in places:
        write(f"{place['slug']}/index.html", render.page(site, place, home=False))
    write("404.html", render.not_found(site))
    write("sitemap.xml", render.sitemap(site))
    write("robots.txt", render.robots(site))
    write(".nojekyll", "")
    og.draw_all(site, out / "og")
    log(f"{len(places)}개 동네, 업소 {len(goodprice['stores']):,}곳, "
        f"자료: {'예시' if sample else 'GenRank'}")
    if not sample and overlap["total"]:
        log(f"겹침: {overlap['same']}/{overlap['total']} "
            f"({overlap['same'] / overlap['total']:.1%}), 확인 못 함 {overlap['unsure']}")
        log(f"AI 답의 커트값: {dict(quotes)}, 견줌: {cost}")
    return site


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
