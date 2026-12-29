import unittest

from haircut import goodprice
from haircut.match import locate, match
from tests.fixtures import CSV, REGIONS

STORES = goodprice.parse(CSV.encode(), "2026-09-30")["stores"]
BY_ID = {r["id"]: r for r in REGIONS}


def store(sido, sigungu, name="집", address=""):
    return {"sido": sido, "sigungu": sigungu, "name": name, "address": address, "menus": []}


class Match(unittest.TestCase):
    def setUp(self):
        self.garam = [s for s in STORES if s["sigungu"] == "가람구"]

    def test_same_ignores_spacing(self):
        state, found = match("별빛미용실", self.garam)
        self.assertEqual((state, found["name"]), ("same", "별빛 미용실"))

    def test_two_stores_with_one_name(self):
        self.assertEqual(match("쌍둥이헤어", self.garam), ("unsure", None))

    def test_similar_is_not_same(self):
        for name in ("별빛헤어", "쌍둥이헤어 가람점"):
            self.assertEqual(match(name, self.garam)[0], "unsure")

    def test_middle_of_a_name_is_not_similar(self):
        self.assertEqual(match("피가나다헤어", [store("a", "b", "가나다헤어")])[0], "none")

    def test_different(self):
        for name in ("처음보는헤어", "미용실", "빛"):
            self.assertEqual(match(name, self.garam)[0], "none")

    def test_common_words_only(self):
        self.assertEqual(match("헤어샵", [store("a", "b", "헤어샵")])[0], "unsure")

    def test_not_strict(self):
        self.assertEqual(match("별빛미용실", self.garam, strict=False)[0], "unsure")


class Locate(unittest.TestCase):
    def find(self, rid):
        return locate(BY_ID[rid], BY_ID, STORES)

    def test_levels(self):
        self.assertEqual(self.find("g")["label"], "가람구")
        self.assertEqual(len(self.find("g")["stores"]), 4)
        seoul = self.find("s")
        self.assertEqual((seoul["label"], len(seoul["stores"]), seoul["strict"]), ("서울 전체", 5, False))
        district = self.find("d")
        self.assertEqual([s["name"] for s in district["stores"]], ["윗마을헤어"])
        self.assertEqual(district["sido"], "경기")

    def test_city_and_gu_in_one_name(self):
        region = {"id": "x", "level": "sigungu", "name_ko": "다솜시 아랫마을구", "parent_id": "k"}
        place = locate(region, BY_ID, STORES)
        self.assertEqual((place["label"], place["strict"]), ("다솜시 아랫마을구", True))
        self.assertEqual([s["name"] for s in place["stores"]], ["아랫마을헤어"])
        place = locate({**region, "name_ko": "다솜시 옆마을구"}, BY_ID, STORES)
        self.assertEqual((len(place["stores"]), place["strict"]), (2, False))
        self.assertIn("다솜시 전체", place["note"])

    def test_same_gu_name_in_other_city(self):
        stores = [store("대전광역시", "서구"), store("부산광역시", "서구")]
        region = {"id": "x", "level": "sigungu", "name_ko": "대전 서구", "parent_id": None}
        self.assertEqual(locate(region, {}, stores)["stores"], stores[:1])

    def test_merged_jeonnam_gwangju(self):
        stores = [store("전남광주통합특별시", "북구"), store("전남광주통합특별시", "여수시")]
        for name, expected in (("광주광역시", stores[:1]), ("전라남도", stores[1:]),
                               ("전남광주통합특별시", stores)):
            region = {"id": "x", "level": "sido", "name_ko": name, "parent_id": None}
            self.assertEqual(locate(region, {}, stores)["stores"], expected)

    def test_split_incheon(self):
        stores = [store("인천광역시", "서해구"), store("인천광역시", "검단구"), store("인천광역시", "연수구")]
        region = {"id": "x", "level": "sigungu", "name_ko": "인천 서구", "parent_id": None}
        place = locate(region, {}, stores)
        self.assertEqual(place["stores"], stores[:2])
        self.assertFalse(place["strict"])
        self.assertIn("행정구역 개편", place["note"])
