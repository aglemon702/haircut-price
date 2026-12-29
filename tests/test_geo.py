import unittest

from haircut import geo
from haircut.build import ROOT, load


def store(sigungu, price, name="집", sido="서울특별시"):
    return {"sido": sido, "sigungu": sigungu, "name": name, "address": "",
            "menus": [{"name": "커트", "price": price}]}


class Nearby(unittest.TestCase):
    def place(self, label, stores=(), level="sigungu", sido="서울특별시"):
        return {"level": level, "label": label, "sido_full": sido, "stores": list(stores)}

    def test_nearest_first_and_never_itself(self):
        own = store("마포구", 9000)
        stores = [own, store("서대문구", 9000), store("강동구", 8000), store("해운대구", 5000, sido="부산광역시")]
        found = geo.nearby(self.place("마포구", [own]), geo.group(stores))
        self.assertEqual([t["name"] for t in found], ["서대문구", "강동구"])

    def test_rest_of_a_divided_city(self):
        found = geo.nearby(self.place("성남시 분당구", sido="경기도"), geo.group([store("성남시", 9000, sido="경기도")]))
        self.assertEqual(found[0]["name"], "성남시")

    def test_every_town_has_a_point(self):
        for s in load(ROOT / "data" / "goodprice_hair.json")["stores"]:
            self.assertIn(f"{s['sido']} {s['sigungu']}", geo.POINTS)

    def test_points_are_in_korea(self):
        for name, (lat, lon) in geo.POINTS.items():
            self.assertTrue(33 < lat < 38.7 and 124.5 < lon < 131, name)
