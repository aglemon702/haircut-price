import json
import re
import unittest
from pathlib import Path

from haircut import talk, words

CASES = json.loads((Path(__file__).parent / "words_cases.json").read_text(encoding="utf-8"))


class Words(unittest.TestCase):
    def test_shared_cases(self):
        """같은 표를 tests/js/lib.test.mjs 도 읽어 두 구현이 갈라지지 않게 한다."""
        for case in CASES:
            with self.subTest(case["text"]):
                cut = [case["text"][a:b] for a, b, _ in words.spans(case["text"])]
                self.assertEqual(cut, case["cut"])
                self.assertEqual([m[0] for m in words.MONEY.finditer(case["text"])], case.get("money", []))
                self.assertEqual("".join(t for t, _ in words.pieces(case["text"])), case["text"])

    def test_shop_names_are_never_cut(self):
        self.assertEqual(words.spans("친절한미용실은 역 앞입니다.", ["친절한미용실"]), [])


class Units(unittest.TestCase):
    TEXT = """### 1. 가나헤어
특징: 시장 앞에 있고 친절한 서비스로 유명합니다.
- 다라살롱: 골목 안에 있고 꼼꼼한 상담을 합니다.
- 처음보는집: 가성비가 좋습니다.
가나헤어와 다라살롱은 모두 저렴합니다.
| 가나헤어 | 합리적인 가격 |
### 고를 때 볼 것
가격이 합리적인 곳을 고르세요.
"""

    def test_only_clear_shops_are_named(self):
        said = dict(talk.units(self.TEXT, ["가나헤어", "다라살롱"]))
        self.assertEqual(said["특징: 시장 앞에 있고 친절한 서비스로 유명합니다."], "가나헤어")
        self.assertEqual(said["- 다라살롱: 골목 안에 있고 꼼꼼한 상담을 합니다."], "다라살롱")
        self.assertIsNone(said["- 처음보는집: 가성비가 좋습니다."])
        self.assertIsNone(said["가나헤어와 다라살롱은 모두 저렴합니다."])
        self.assertIsNone(said["가격이 합리적인 곳을 고르세요."])

    def test_generic_brackets_are_not_names(self):
        said = dict(talk.units("### 미용실 고르기\n시술 전에 꼼꼼히 봅니다.", ["가나 (미용실)"]))
        self.assertIsNone(said["시술 전에 꼼꼼히 봅니다."])

    def test_cheap_claims(self):
        for text, shop, expected in (
                ("가성비가 좋은 곳입니다.", None, True),
                ("선호하는 조건 (1:1 샵, 가성비 등)", None, False),
                ("원하는 스타일(펌, 가성비)에 따라 고르세요.", None, False),
                ("첫 방문 할인을 쓰면 더 합리적인 가격입니다.", None, False),
                ("저렴한 곳은 아니라고 합니다.", "가나", False),
                ("친절한 곳입니다.", "가나", False)):
            with self.subTest(text):
                self.assertEqual(talk.says_cheap(text, shop), expected)


class Quotable(unittest.TestCase):
    def test_kept_as_written_without_the_label(self):
        item = talk.quotable("- 가나헤어: 시장 앞에 있고 합리적인 가격에 커트를 받을 수 있는 곳입니다.", "가나헤어")
        self.assertEqual(item["text"], "시장 앞에 있고 합리적인 가격에 커트를 받을 수 있는 곳입니다.")

    def test_doubtful_sentences_are_left_out(self):
        for text in ("시장 앞에 있고 친절한데 다만 값이 비싸다는 평도 있는 곳입니다.",
                     "홍길동 원장이 꼼꼼한 상담을 하는 시장 앞의 작은 미용실입니다.",
                     "첫 방문 할인을 받으면 합리적인 가격에 커트를 받을 수 있는 곳입니다.",
                     "시장 앞에 있고 다라살롱처럼 친절한 서비스를 하는 미용실입니다.",
                     "전화 02-123-4567 로 예약하는 친절한 동네 미용실이라고 합니다.",
                     "| 가나헤어 | 합리적인 가격과 꼼꼼한 상담으로 이름난 곳 |",
                     "친절한 곳입니다.", "시장 앞에 있고 예약을 받는 1:1 맞춤 미용실입니다.",
                     "시장 앞에 있고 친절한 곳입니다. " * 12):
            with self.subTest(text):
                self.assertIsNone(talk.quotable(text, "가나헤어"))

    def test_role_without_a_name_is_fine(self):
        self.assertIsNotNone(talk.quotable("대표 원장이 꼼꼼한 상담을 하는 시장 앞의 작은 미용실입니다.", "가나헤어"))

    def test_choose_two_different_shops(self):
        def item(shop, model, text):
            return {"shop": shop, "model": model, **talk.quotable(text, shop)}
        first = item("가", "A", "시장 앞에 있고 합리적인 가격에 꼼꼼한 상담을 하는 곳입니다.")
        same = item("가", "B", "시장 앞에 있고 저렴한 가격에 친절한 서비스를 하는 곳입니다.")
        other = item("나", "A", "시장 뒤에 있고 예약제로 운영하는 친절한 곳입니다.")
        picked = talk.choose([other, same, first])
        self.assertEqual(sorted(p["shop"] for p in picked), ["가", "나"])
        self.assertEqual(picked, talk.choose([first, other, same]))
        self.assertTrue(all(len(p["text"]) <= 200 for p in picked))

    def test_pairs(self):
        self.assertEqual(talk.praise_pairs("1:1 꼼꼼한 상담과 친절한 서비스를 합니다."), {"꼼꼼한 상담", "친절한 서비스"})

    def test_clean_drops_sources(self):
        text = talk.clean("좋은 곳입니다.[1, 2] ([a.com](https://a.com/x)) [가나](https://b.kr)\n\n[1] [제목](https://c)")
        self.assertFalse(re.search(r"http|\[|a\.com", text))
        self.assertIn("가나", text)
