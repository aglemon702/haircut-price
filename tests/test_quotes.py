"""커트 가격 뽑기. 문장 모양은 실제 답을 본떴고 가게 이름과 값은 지어냈다."""
import unittest

from haircut.quotes import amount, extract

NAMES = ["가나헤어 역삼점", "가나헤어", "다라살롱", "MABA Hair (마바헤어)"]


def cuts(text, names=NAMES):
    return [(shop, q["price"], q["name"]) for shop, q in extract(text, names)]


def under(text):
    return [(price, name) for _, price, name in cuts(f"#### 다라살롱\n\n{text}")]


class Amount(unittest.TestCase):
    def test_ways_to_write_a_price(self):
        for text, value in {"22,000": 22000, "15000": 15000, "2만": 20000, "2만 5천": 25000,
                            "2만5천": 25000, "2만 2,000": 22000, "1만 6,200": 16200, "2.5만": 25000,
                            "11만 5,000": 115000}.items():
            self.assertEqual(amount(text), value, text)


class Accept(unittest.TestCase):
    def test_plain_cuts(self):
        self.assertEqual(under("남성 커트는 **2만 원**, 여성 커트는 2만 5천 원입니다. [1]"),
                         [(20000, "남성 커트"), (25000, "여성 커트")])
        self.assertEqual(under("앞머리 커트는 5천 원이고, 디자이너 커트는 20,000원입니다."),
                         [(20000, "디자이너 커트")])
        self.assertEqual(under("여성 커트 22,000원·남성 커트 20,000원으로 안내돼 있어요."),
                         [(22000, "여성 커트"), (20000, "남성 커트")])
        self.assertEqual(under("커트는 기본 커트가 40,000원, 디자인 커트가 45,000원이에요."),
                         [(40000, "기본 커트"), (45000, "디자인 커트")])

    def test_range_uses_the_low_end(self):
        text = "#### 다라살롱\n디자인 커트는 **3만 5천 ~ 5만 원**입니다."
        self.assertEqual(extract(text, NAMES), [("다라살롱", {"price": 35000, "name": "디자인 커트", "from": True})])
        self.assertTrue(extract("#### 다라살롱\n커트는 2만 원부터예요.", NAMES)[0][1]["from"])

    def test_table(self):
        text = ("| 메뉴 | 다라살롱 | 가나헤어 역삼점 |\n|---|---:|---:|\n| 남성 커트 | 20,000원 | 25,000원 |\n"
                "| 학생 커트 | 15,000원 | — |\n| 일반펌 | 90,000원 | 80,000원 |")
        self.assertEqual(cuts(text), [("다라살롱", 20000, "남성 커트"), ("가나헤어 역삼점", 25000, "남성 커트")])
        text = "| 미용실 | 커트 | 펌 |\n|---|---|---|\n| 다라살롱 | 30,000원 | 90,000원 |"
        self.assertEqual(cuts(text), [("다라살롱", 30000, "커트")])


class Reject(unittest.TestCase):
    def test_discounts(self):
        for text in ("첫 방문 커트는 15,000원입니다.",
                     "**첫 방문이라면 할인**을 비교해 보세요. 남성 커트는 15,000원입니다.",
                     "이벤트가로 여성 커트 15,000원이 안내돼 있어요.",
                     "커트는 네이버 예약 시 24,000원입니다.",
                     "여성 커트는 네이버페이 결제 시 22,000원, 남성 커트는 20,000원입니다.",
                     "커트는 1만 원 할인됩니다."):
            self.assertEqual(under(text), [], text)

    def test_discount_price_repeated_in_a_table(self):
        text = ("#### 다라살롱\n첫 방문 커트는 15,000원입니다.\n\n### 비교\n"
                "| 메뉴 | 다라살롱 |\n|---|---|\n| 커트 | 15,000원 |")
        self.assertEqual(cuts(text), [])

    def test_odd_prices_look_discounted(self):
        for price in ("14,400", "19,800", "6,900", "2만 9,750"):
            self.assertEqual(under(f"커트는 {price}원입니다."), [], price)

    def test_other_services(self):
        for text in ("학생 커트는 15,000원입니다.", "앞머리 커트는 10,000원입니다.", "커트와 다운펌은 36,000원입니다.",
                     "일반펌+컷 60,000원", "커트가 포함된 펌은 55,000원입니다.", "단발 커트는 13만 원입니다.",
                     "아동 커트는 20,000원입니다.", "커트 비용을 본다면 뿌리염색은 40,000원입니다.",
                     "커트 1만 원대로 부담이 적어요."):
            self.assertEqual(under(text), [], text)


class WhosePrice(unittest.TestCase):
    def test_longest_name_wins(self):
        self.assertEqual(cuts("- **가나헤어 역삼점**: 커트는 20,000원입니다."), [("가나헤어 역삼점", 20000, "커트")])

    def test_name_in_parentheses(self):
        self.assertEqual(cuts("- 마바헤어: 커트 20,000원")[0][0], "MABA Hair (마바헤어)")

    def test_unknown_shop_does_not_inherit(self):
        for text in ("#### 다라살롱\n좋아요.\n\n#### 모르는집\n커트는 20,000원입니다.",
                     "- **다라살롱**: 좋아요.\n- **모르는집**: 커트는 20,000원입니다.",
                     "- **다라살롱**: 좋아요.\n\n이 동네 커트는 20,000원쯤입니다."):
            self.assertEqual(cuts(text), [], text)

    def test_two_shops_in_one_line(self):
        self.assertEqual(cuts("다라살롱과 마바헤어의 커트는 20,000원입니다."), [])
