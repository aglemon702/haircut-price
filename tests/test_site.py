import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

from haircut import genrank, goodprice, og, render, sample
from haircut.build import ROOT, build, finding_text, load
from tests.fixtures import CSV, FakeApi

URL = "https://example.org/haircut"


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids, self.links, self.text = [], [], ""
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        for key in ("href", "src"):
            if attrs.get(key):
                self.links.append(attrs[key])

    def handle_data(self, data):
        self.text += data


def make(folder, api, mode, prices):
    client = genrank.Client(api, per_minute=0, sleep=lambda s: None)
    data = genrank.collect(client, mode, log=lambda m: None)
    out = Path(folder) / "dist"
    return out, build(data, prices, out, URL, log=lambda m: None)


class LiveSite(unittest.TestCase):
    """지어낸 자료를 실제 자료인 것처럼 넣어, 키를 받은 뒤의 화면을 시험한다."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        with mock.patch.object(og, "draw"):
            cls.out, cls.site = make(cls.folder.name, FakeApi(), "live",
                                     goodprice.parse(CSV.encode(), "2026-09-30"))
        cls.garam = (cls.out / "garam/index.html").read_text()

    def test_no_sample_marks(self):
        for path in self.out.rglob("*.html"):
            text = path.read_text()
            self.assertNotIn("예시", text, path)
            self.assertNotIn("noindex", text, path)

    def test_finding_is_counted(self):
        # 가람구 4곳 가운데 1곳. 서울 전체와 자치구가 아닌 구는 겹쳐 세지 않는다.
        self.assertEqual(self.site["overlap"], {"total": 4, "same": 1, "unsure": 1})
        self.assertIn("미용실 4곳 가운데", self.garam)
        self.assertIn("이름이 같은 곳은 1곳입니다.", self.garam)

    def test_finding_sentences(self):
        self.assertIn("1,000곳 가운데", finding_text({"total": 1000, "same": 9}))
        self.assertIn("한 곳도 없습니다", finding_text({"total": 1000, "same": 0}))
        self.assertEqual(finding_text({"total": 0, "same": 0}), "")

    def test_overlap_marked_on_both_sides(self):
        self.assertIn("AI 답에 같은 이름", self.garam)
        self.assertIn("가격 공개 업소와 같은 이름", self.garam)
        self.assertIn("확인 못 함</p>", self.garam)
        self.assertIn("AI 3개 중 2개가 불렀어요", self.garam)

    def test_outside_text_is_escaped(self):
        self.assertNotIn("<img src=x>", self.garam)
        self.assertNotIn("<b>꺾쇠", self.garam)
        self.assertIn("&lt;img src=x&gt;", self.garam)

    def test_quotes_say_where_they_came_from(self):
        def shop(model=None):
            return {"quote": {"model": model}} if model else {}
        self.assertIn("모두 가 한 곳의 답", render.quote_lead({"shops": [shop("가"), shop("가"), shop()]}))
        self.assertIn("그중 2곳은 가의 답", render.quote_lead({"shops": [shop("가"), shop("가"), shop("나")]}))
        self.assertIn("가격이 없었습니다", render.quote_lead({"shops": [shop()]}))
        row = render.called_row({"answered": 6, "sido": "서울", "label": "가람구", "level": "sigungu"}, {
            "name": "가나", "models": ["가"], "state": "none",
            "quote": {"price": 20000, "name": "커트", "from": False, "model": "가"}})
        self.assertIn("가 답에 적힌 가격, 확인 안 됨", row)
        self.assertNotIn("data-cut", row)

    def test_place_index_cannot_break_out(self):
        site = {"places": [{"slug": "a", "level": "sido", "label": "</script>", "aliases": ["홍대"]}]}
        text = render.place_index(site)
        self.assertEqual(text.count("</script>"), 1)
        self.assertIn("홍대", text)

    def test_priced_shop_is_never_cut_off(self):
        shops = [{"id": i, "state": "none"} for i in range(20)] + [{"id": 99, "state": "same"}]
        shown = [s["id"] for s in render.shown_shops(shops)]
        self.assertEqual(shown, [*range(9), 99])

    def test_empty_messages(self):
        text = (self.out / "naru/index.html").read_text()
        self.assertIn("이름을 대지 않았습니다", text)
        self.assertIn("가격이 적힌 곳이 없습니다", text)
        self.assertNotIn('id="none" hidden', text)

    def test_source_week_and_cautions(self):
        for words in ("2026년 12월 20일에 시작한 주", "GenRank.com", "2026년 9월 30일 기준",
                      "전화로 확인", "품질 순위가 아닙니다"):
            self.assertIn(words, self.garam)


class SampleSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        with mock.patch.object(og, "draw"):
            cls.out, cls.site = make(cls.folder.name, sample.transport, "sample",
                                     load(ROOT / "data" / "goodprice_hair.json"))
        cls.pages = {p.relative_to(cls.out).as_posix(): p.read_text()
                     for p in cls.out.rglob("index.html")}

    def test_every_page_is_marked(self):
        self.assertEqual(len(self.pages), 74)
        for name, text in self.pages.items():
            self.assertIn('class="sample-banner"', text, name)
            self.assertIn("noindex", text, name)
            self.assertNotIn('class="finding"', text, name)
            self.assertNotIn("AI 답에 같은 이름", text, name)

    def test_titles_and_descriptions_differ(self):
        for pattern in (r"<title>(.*?)</title>", r'name="description" content="(.*?)"',
                        r'rel="canonical" href="(.*?)"'):
            found = [re.search(pattern, text).group(1) for text in self.pages.values()]
            self.assertEqual(len(set(found)), len(found), pattern)

    def test_ids_and_local_links(self):
        for name, text in self.pages.items():
            page = Page(text)
            self.assertEqual(len(page.ids), len(set(page.ids)), name)
            base = (self.out / name).parent
            for link in page.links:
                if link.startswith("http"):
                    continue
                target = (base / link.split("?")[0]).resolve()
                self.assertTrue(target.is_file() or (target / "index.html").is_file(), f"{name}: {link}")

    def test_script_ids_exist(self):
        wanted = set(re.findall(r'\$\("([a-z-]+)"\)', (ROOT / "static/app.js").read_text()))
        self.assertLessEqual(wanted, set(Page(self.pages["index.html"]).ids))

    def test_failed_region_explains(self):
        self.assertIn("자료를 받지 못했습니다", self.pages["seoul-yongsan/index.html"])

    def test_scripts_share_one_version(self):
        version = self.site["version"]
        self.assertIn(f"app.js?v={version}", self.pages["index.html"])
        self.assertIn(f'"./lib.js?v={version}"', (self.out / "static/app.js").read_text())

    def test_sitemap(self):
        tree = ET.parse(self.out / "sitemap.xml")
        urls = [e.text for e in tree.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
        self.assertEqual(len(urls), 74)
        self.assertEqual(urls[0], URL + "/")
        self.assertIn(f"{URL}/seoul-mapo/", urls)

    def test_not_found_page_works_at_any_depth(self):
        self.assertIn('href="/haircut/static/style.css?v=', (self.out / "404.html").read_text())

    def test_share_images_point_to_place(self):
        if og.available():
            self.assertIn(f"{URL}/og/seoul-mapo.png", self.pages["seoul-mapo/index.html"])


class ShareImage(unittest.TestCase):
    def test_draw_or_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            site = {"places": [], "sample": True}
            og.draw_all(site, Path(folder) / "og")
            data = (Path(folder) / "og/home.png").read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual((int.from_bytes(data[16:20]), int.from_bytes(data[20:24])), (1200, 630))
