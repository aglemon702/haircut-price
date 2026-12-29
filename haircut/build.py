"""받아 둔 자료로 dist/ 에 정적 사이트를 만든다."""
import hashlib
import json
import re
import shutil
from collections import Counter
from pathlib import Path

from . import geo, og, render
from .match import locate, match
from .menus import cheapest, classify
from .words import MONEY, RULES

ROOT = Path(__file__).resolve().parent.parent
ORDER = {"sigungu": 0, "district": 1, "sido": 2}


def prepare_store(store):
    menus = [{**m, "kind": classify(m["name"])[0]} for m in store["menus"] if m["price"]]
    return {**store, "menus": menus, "cut": cheapest(store["menus"], "cut")}


def cuts(stores):
    return [s["cut"]["price"] for s in stores if s["cut"]]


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
                  for s in stores if s["cut"]]
        stores.sort(key=lambda s: (s["cut"]["price"], s["name"]))
        places.append({
            **place, "slug": region["slug"], "id": region["id"], "parent_id": region["parent_id"],
            "question": region.get("question") or "", "sentences": region.get("sentences") or [],
            "answers": region.get("answers") or [], "praise": region.get("praise") or {},
            "status": region["status"], "week": region.get("week"),
            "answered": region.get("answered", 0), "shops": shops,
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


def count_talk(places, least=50):
    """싸거나 적당하다고 한 답 가운데 금액이 하나도 없는 답을 센다."""
    models = {}
    for answer in (a for p in places for a in p["answers"]):
        row = models.setdefault(answer["model"], Counter())
        row.update(answers=1, money=answer["money"], cheap=answer["cheap"],
                   bare=answer["cheap"] and not answer["money"])
    total = sum(models.values(), Counter())
    return {"models": {k: models[k] for k in sorted(models)}, **{k: total[k] for k in ("answers", "money", "cheap", "bare")},
            # 싸다고 한 답이 넉넉히 있고 그 절반 넘게 금액이 없을 때만 말한다.
            "clear": total["cheap"] >= least and total["bare"] * 2 > total["cheap"]}


def count_praise(places, shops=20, towns=15):
    """똑같은 칭찬을 가장 많은 가게에 붙인 말. 시도 전체와 그 안의 구에 함께 나온 가게는 한 번만 센다."""
    by_id, found = {p["id"]: p for p in places}, {}
    for place in places:
        for pair, names in place["praise"].items():
            found.setdefault(pair, set()).update((place["id"], n) for n in names)
    rows = []
    for pair, marks in found.items():
        marks = {(i, n) for i, n in marks if (by_id[i]["parent_id"], n) not in marks}
        rows.append({"words": pair, "shops": len(marks), "towns": len({i for i, _ in marks})})
    rows.sort(key=lambda r: (-r["shops"], r["words"]))
    clear = bool(rows) and rows[0]["shops"] >= shops and rows[0]["towns"] >= towns
    return {"rows": rows[:6], "clear": clear}


def home_score(place):
    """처음 온 사람에게 보일 동네: 값에 대한 말과 칭찬을 함께 자르고, 값이 공개된 곳도 있는 동네."""
    if not place["sentences"]:
        return (0,)
    first = place["sentences"][0]
    kinds = [kind for _, kind in first["pieces"] if kind]
    return (1, len(place["stores"]) >= 3, "value" in kinds and "praise" in kinds,
            len(first["text"]) <= 80, not MONEY.search(first["text"]), min(len(kinds), 4),
            len(place["stores"]), place["slug"])


def choose_home(places):
    return max(places, key=home_score)


def copy_static(target):
    """파일 주소에 내용의 해시를 붙여, 새 HTML 이 브라우저에 남은 옛 스크립트와 섞이지 않게 한다."""
    shutil.copytree(ROOT / "static", target)
    rules = {k: v for k, v in RULES.items() if k != "about"}
    (target / "words.js").write_text(
        f"export default {json.dumps(rules, ensure_ascii=False)};\n", encoding="utf-8")
    names = ("app.js", "lib.js", "stage.js", "words.js", "style.css", "fonts.css")
    version = hashlib.sha256(b"".join((target / n).read_bytes() for n in names)).hexdigest()[:10]
    for name in ("app.js", "stage.js"):
        text = (target / name).read_text(encoding="utf-8")
        (target / name).write_text(re.sub(r'(from "\./\w+\.js)"', rf'\1?v={version}"', text), encoding="utf-8")
    return version


def build(genrank, goodprice, out, site_url, log=print):
    sample = genrank["mode"] != "live"
    places = prepare_places(genrank, goodprice)
    site = {
        "url": site_url.rstrip("/"), "sample": sample, "as_of": goodprice["as_of"], "places": places,
        "leaf": genrank["leaf"], "week": max((p["week"] or "" for p in places), default=""),
        "talk": count_talk(places), "praise": count_praise(places), "overlap": find_overlap(places),
    }
    if out.exists():
        shutil.rmtree(out)
    site["version"] = copy_static(out / "static")

    def write(path, text):
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    home = choose_home(places)
    write("index.html", render.page(site, home, home=True))
    for place in places:
        write(f"{place['slug']}/index.html", render.page(site, place, home=False))
    write("found/index.html", render.found(site))
    write("404.html", render.not_found(site))
    write("sitemap.xml", render.sitemap(site))
    write("robots.txt", render.robots(site))
    # 다음 갱신 때 올라가 있는 자료가 어느 주의 것인지 알아보는 데 쓴다.
    write("week.json", json.dumps({"week": site["week"], "sample": sample}))
    write(".nojekyll", "")
    og.draw_all(site, home, out / "og")
    talk = site["talk"]
    quoted = sum(bool(p["sentences"]) for p in places)
    log(f"{len(places)}개 동네(문장이 있는 곳 {quoted}), 업소 {len(goodprice['stores']):,}곳, "
        f"자료: {'예시' if sample else 'GenRank ' + site['week']}")
    if not sample:
        log(f"답 {talk['answers']}개, 싸거나 적당하다고 한 답 {talk['cheap']}개, 그중 금액이 없는 답 {talk['bare']}개, "
            f"문장 {'보임' if talk['clear'] else '숨김'}")
        log(f"되풀이한 칭찬: {site['praise']['rows'][:3]}, 문장 {'보임' if site['praise']['clear'] else '숨김'}")
        log(f"이름이 같은 착한가격업소: {site['overlap']}")
    return site


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
