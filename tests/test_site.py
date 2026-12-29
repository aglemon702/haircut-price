import html
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock
from urllib.parse import quote

from haircut import genrank, goodprice, og, render, sample
from haircut.build import ROOT, build, load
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

    def test_overlap_is_counted(self):
        # 가람구 4곳 가운데 1곳. 서울 전체와 자치구가 아닌 구는 겹쳐 세지 않는다.
        self.assertEqual(self.site["overlap"], {"total": 4, "same": 1, "unsure": 1})
        self.assertIn("AI 답에도 같은 이름이 있습니다", self.garam)
        self.assertIn("값이 공개된 업소와 같은 이름", self.garam)
        self.assertIn("같은 곳인지 확인 못 함", self.garam)
        self.assertIn("AI 3개 중 2개가 부름", self.garam)

    def test_thin_facts_are_hidden(self):
        self.assertNotIn('class="facts"', self.garam)
        self.assertNotIn("금액이 하나도 없었습니다", (self.out / "found/index.html").read_text())

    def test_sentence_is_in_the_first_html(self):
        self.assertIn('data-kind="value">합리적인 가격에</button> <button type="button" class="w" data-kind="praise">꼼꼼한 상담을</button>', self.garam)
        self.assertIn('<b class="won">12,000원</b>', self.garam)
        self.assertEqual(self.garam.count('class="scene"'), 2)
        self.assertIn('"price": 12000', html.unescape(self.garam))

    def test_genrank_links_sit_next_to_the_data(self):
        for link in ("https://www.genrank.com/ko-kr/q/hair--garam", "https://www.genrank.com/ko-kr/c/hair/r/garam",
                     "https://www.genrank.com/ko-kr/e/" + quote("별빛미용실-garam")):
            self.assertIn(f'href="{link}"', self.garam)
        for block in re.findall(r'<article class="scene".*?</article>', self.garam, re.S) + re.findall(
                r'<details class="calls">.*?</details>', self.garam, re.S):
            if "blockquote" in block and "long" in block:
                continue
            self.assertIn("/ko-kr/q/hair--garam", block)
            self.assertIn("2026년 12월 20일에 시작한 주", block)

    def test_no_link_without_a_slug(self):
        self.assertEqual(render.shop_name({"sample": False}, {"name": "<가>"}), "&lt;가&gt;")

    def test_outside_text_is_escaped(self):
        self.assertNotIn("<img src=x>", self.garam)
        self.assertNotIn("<b>꺾쇠", self.garam)
        self.assertIn("&lt;img src=x&gt;", self.garam)

    def test_quotes_say_where_they_came_from(self):
        row = render.called_row({"sample": False}, {"answered": 6, "sido": "서울", "label": "가람구", "level": "sigungu"}, {
            "name": "가나", "models": ["가"], "state": "none",
            "quote": {"price": 20000, "name": "커트", "from": False, "model": "가"}})
        self.assertIn("가 답에 적힌 커트 20,000원, 확인 안 됨", row)

    def test_place_index_cannot_break_out(self):
        site = {"places": [{"slug": "a", "level": "sido", "label": "</script>", "aliases": ["홍대"], "sentences": []}]}
        text = render.place_index(site)
        self.assertEqual(text.count("</script>"), 1)
        self.assertIn("홍대", text)

    def test_priced_shop_is_never_cut_off(self):
        shops = [{"name": i, "state": "none"} for i in range(20)] + [{"name": 98, "state": "same"}, {"name": 99, "state": "none"}]
        shown = [s["name"] for s in render.shown_shops({"shops": shops, "sentences": [{"shop": 99}]})]
        self.assertEqual(shown, [*range(8), 98, 99])

    def test_empty_messages(self):
        text = (self.out / "naru/index.html").read_text()
        self.assertIn("이름을 대지 않았습니다", text)
        self.assertIn("커트 값이 공개된 착한가격업소가 없습니다", text)
        self.assertNotIn('class="talk" data-count', text)

    def test_source_week_and_cautions(self):
        for words in ("2026년 12월 20일에 시작한 주", "GenRank.com", "2026년 9월 30일 기준",
                      "가게에 확인하세요", "품질 순위가 아니고", "동네 평균이 아닙니다"):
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
        self.assertEqual(len(self.pages), 75)
        for name, text in self.pages.items():
            self.assertIn('class="sample-banner"', text, name)
            self.assertIn("noindex", text, name)
            self.assertNotIn('class="facts"', text, name)
            self.assertNotIn("genrank.com/ko-kr", text, name)  # 지어낸 이름을 실제 쪽에 잇지 않는다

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
        for name in ("lib", "stage", "words"):
            self.assertIn(f'"./{name}.js?v={version}"', (self.out / "static/app.js").read_text())
        self.assertIn(f'"./lib.js?v={version}"', (self.out / "static/stage.js").read_text())

    def test_sitemap(self):
        tree = ET.parse(self.out / "sitemap.xml")
        urls = [e.text for e in tree.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
        self.assertEqual(len(urls), 75)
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
            site = {"places": [], "sample": True, "talk": {"clear": False}}
            og.draw_all(site, {"sentences": []}, Path(folder) / "og")
            data = (Path(folder) / "og/home.png").read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual((int.from_bytes(data[16:20]), int.from_bytes(data[20:24])), (1200, 630))
