"""가까운 시군구를 찾는다. 좌표는 Wikidata 의 대표 지점이라 거리는 어림값이다."""
import json
import math
from pathlib import Path

from .menus import KINDS, cheapest

POINTS = json.loads((Path(__file__).resolve().parent.parent / "data" / "places.json")
                    .read_text(encoding="utf-8"))["points"]
REACH_KM, TOWNS, PER_KIND = 25, 3, 6


def distance(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(h))


def group(stores):
    towns = {}
    for store in stores:
        towns.setdefault((store["sido"], store["sigungu"]), []).append(store)
    return towns


def origin(place):
    if place["level"] == "sido":
        if place["sido_full"] in POINTS:
            return POINTS[place["sido_full"]]
        own = {(s["sido"], s["sigungu"]) for s in place["stores"]}
        points = [POINTS[" ".join(k)] for k in own if " ".join(k) in POINTS]
        return [sum(axis) / len(points) for axis in zip(*points)] if points else None
    full = f"{place['sido_full']} {place['label']}"
    return POINTS.get(full) or POINTS.get(" ".join(full.split()[:2]))


def nearby(place, towns):
    """가까운 순서로 시군구 세 곳까지. 시술마다 싼 업소 몇 곳씩만 담는다."""
    here = origin(place)
    if not here:
        return []
    own = {id(s) for s in place["stores"]}
    found = []
    for (sido, sigungu), stores in towns.items():
        point = POINTS.get(f"{sido} {sigungu}")
        rest = [s for s in stores if id(s) not in own]
        km = distance(here, point) if point else REACH_KM + 1
        if not rest or km > REACH_KM:
            continue
        keep = []
        for kind in KINDS:
            priced = [s for s in rest if cheapest(s["menus"], kind)]
            priced.sort(key=lambda s: cheapest(s["menus"], kind)["price"])
            keep += [s for s in priced[:PER_KIND] if not any(s is k for k in keep)]
        if keep:
            found.append({"sido": sido, "name": sigungu, "km": max(1, round(km)), "stores": keep})
    return sorted(found, key=lambda t: (t["km"], t["name"]))[:TOWNS]
