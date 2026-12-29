"""센 값이 문장이 될 조건과 셈을 시험한다."""
import unittest

from haircut.build import choose_home, count_praise, count_talk


def answers(count, cheap, money, model="가"):
    return [{"model": model, "cheap": cheap, "money": money}] * count


class Talk(unittest.TestCase):
    def test_counts(self):
        talk = count_talk([{"answers": answers(40, True, False) + answers(5, False, True)},
                           {"answers": answers(20, True, True, "나")}])
        self.assertEqual([talk[k] for k in ("answers", "money", "cheap", "bare", "clear")], [65, 25, 60, 40, True])
        self.assertEqual(talk["models"]["나"]["bare"], 0)

    def test_hidden_when_thin_or_not_most(self):
        self.assertFalse(count_talk([{"answers": answers(49, True, False)}])["clear"])
        self.assertFalse(count_talk([{"answers": answers(30, True, False) + answers(30, True, True)}])["clear"])
        self.assertFalse(count_talk([])["clear"])


class Praise(unittest.TestCase):
    def test_city_and_its_district_count_once(self):
        places = [{"id": "s", "parent_id": None, "praise": {"꼼꼼한 상담": ["a", "b"]}},
                  {"id": "g", "parent_id": "s", "praise": {"꼼꼼한 상담": ["a", "c"]}},
                  {"id": "d", "parent_id": None, "praise": {"꼼꼼한 상담": ["a"], "친절한 응대": ["a"]}}]
        praise = count_praise(places)
        self.assertEqual(praise["rows"][0], {"words": "꼼꼼한 상담", "shops": 4, "towns": 3})
        self.assertFalse(praise["clear"])
        self.assertTrue(count_praise(places, shops=4, towns=3)["clear"])
        self.assertFalse(count_praise([])["clear"])


class Home(unittest.TestCase):
    def test_prefers_a_place_with_something_to_cut(self):
        def place(slug, *kinds):
            pieces = [["말", k] for k in kinds]
            return {"slug": slug, "stores": [1, 2, 3], "sentences": [{"text": "말", "pieces": pieces}] if kinds else []}
        both = place("a", "value", "praise")
        self.assertIs(choose_home([place("z"), place("y", "praise"), both]), both)
