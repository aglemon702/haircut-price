import json
import tempfile
import unittest
from pathlib import Path

from haircut import goodprice, menus
from haircut.build import ROOT, load
from tests.fixtures import CSV


class Menus(unittest.TestCase):
    def test_classify(self):
        cases = {
            "커트": ("cut", True), "컷트(여)": ("cut", True), "미용료(커트)": ("cut", True),
            "남녀성인커트": ("cut", True), "퍼머": ("perm", True), "일반펌": ("perm", True),
            "뿌리염색": ("color", True),
            "학생커트": ("cut", False), "커트(75세 이상)": ("cut", False),
            "파마(경로)": ("perm", False), "앞머리컷": ("cut", False), "다운펌": ("perm", False),
            "커트+염색": (None, False), "퍼머후커트": (None, False), "염색(컷포함)": (None, False),
            "속눈썹펌": (None, False), "손젤": (None, False), "드라이": (None, False),
        }
        for name, expected in cases.items():
            with self.subTest(name):
                self.assertEqual(menus.classify(name), expected)

    def test_price(self):
        self.assertEqual(menus.parse_price("12,000 "), 12000)
        self.assertEqual(menus.parse_price("8000원"), 8000)
        for bad in ("0 ", "", None, "문의", "10000~"):
            self.assertIsNone(menus.parse_price(bad))

    def test_clean_entities(self):
        self.assertEqual(menus.clean("커트\t \t "), "커트")
        self.assertEqual(menus.clean("16&amp;apos;붙임머리"), "16'붙임머리")


class GoodPrice(unittest.TestCase):
    def test_parse_keeps_hair_only_and_drops_contacts(self):
        for encoding in ("utf-8-sig", "cp949"):
            data = goodprice.parse(CSV.encode(encoding), "2026-09-30")
            self.assertEqual(len(data["stores"]), 7)
            self.assertNotIn("연락처제거시험", json.dumps(data, ensure_ascii=False))

    def test_changed_columns_stop(self):
        with self.assertRaises(goodprice.SourceError):
            goodprice.parse("이름,값\na,1\n".encode(), "2026-09-30")

    def _portal(self, captcha):
        page = ('"alternateName":"행정안전부_착한가격업소 현황_20261231" '
                "fn_fileDataDown('3045247', 'uddi:0a-1b', '','1', '2')")

        def fetch(url, data=None):
            if url == goodprice.PAGE:
                return page.encode()
            if "selectFileDataDownload" in url:
                return b'{"status": true, "atchFileId": "F", "fileDetailSn": "1"}'
            if "check-limit" in url:
                return json.dumps({"needCaptcha": captcha}).encode()
            return CSV.encode()
        return fetch

    def test_download(self):
        raw, as_of = goodprice.download(self._portal(False))
        self.assertEqual((raw, as_of), (CSV.encode(), "2026-12-31"))

    def test_download_stops_at_captcha(self):
        with self.assertRaises(goodprice.SourceError):
            goodprice.download(self._portal(True))

    def test_save_round_trip(self):
        data = goodprice.parse(CSV.encode(), "2026-09-30")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.json"
            goodprice.save(data, path)
            self.assertEqual(load(path), data)

    def test_committed_data(self):
        data = load(ROOT / "data" / "goodprice_hair.json")
        self.assertRegex(data["as_of"], r"^\d{4}-\d\d-\d\d$")
        self.assertGreater(len(data["stores"]), 1000)
        for store in data["stores"]:
            self.assertEqual(set(store), {"sido", "sigungu", "name", "address", "menus"})
            self.assertNotRegex(json.dumps(store, ensure_ascii=False), r"0\d{1,2}-\d{3,4}-\d{4}")
