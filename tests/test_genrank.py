import http.server
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from haircut import genrank, sample
from tests.fixtures import LEAF, REGIONS, FakeApi


def client(api, **options):
    waits = []
    made = genrank.Client(api, per_minute=0, sleep=waits.append, **options)
    return made, waits


class Collect(unittest.TestCase):
    def test_collect(self):
        api = FakeApi()
        data = genrank.collect(client(api)[0], "live", log=lambda m: None)
        self.assertEqual(data["leaf"], LEAF)
        self.assertTrue(all(params["language"] == "ko" for _, params in api.seen))
        paths = [path for path, _ in api.seen]
        self.assertIn("/questions/hair--garam/results", paths)
        self.assertNotIn("/questions/hair--hidden/results", paths)  # 공개되지 않은 짝
        garam = next(r for r in data["regions"] if r["slug"] == "garam")
        self.assertEqual(garam["answered"], 3)  # 실패한 응답은 세지 않는다
        self.assertEqual(garam["shops"][0]["name"], "별빛미용실")
        self.assertEqual(garam["shops"][0]["models"], ["모델0", "모델1"])
        self.assertEqual(garam["shops"][0]["slug"], "별빛미용실-garam")
        self.assertEqual(garam["question"], "garam 미용실 추천해 줘")
        self.assertNotIn("원문", str(data))

    def test_what_is_kept_from_the_answers(self):
        garam = next(r for r in genrank.collect(client(FakeApi())[0], "live", log=lambda m: None)["regions"]
                     if r["slug"] == "garam")
        self.assertEqual({s["shop"] for s in garam["sentences"]}, {"별빛미용실", "쌍둥이헤어"})
        self.assertEqual([(a["cheap"], a["money"]) for a in garam["answers"]], [(True, True), (False, False), (False, False)])
        self.assertEqual(garam["praise"], {"꼼꼼한 상담": ["별빛미용실"], "친절한 서비스": ["쌍둥이헤어"]})
        self.assertEqual(next(s for s in garam["sentences"] if s["shop"] == "쌍둥이헤어")["slug"], "쌍둥이헤어-garam")

    def test_services_dropped_and_spellings_merged(self):
        def answer(model, text, *names):
            return {"model_id": model, "status": "ok", "response_text": text,
                    "entities": [{"id": n, "name": n} for n in names]}
        result = genrank.summarize({"responses": [
            answer("a", "커트 2만 5천 원", "가나", "네이버 예약", "다라 (강변점)"),
            answer("b", "3개 지점을 원하면", "가나 (GANA)", "다라 (언덕점)")]})
        self.assertEqual([(s["name"], len(s["models"])) for s in result["shops"]],
                         [("가나", 2), ("다라 (강변점)", 1), ("다라 (언덕점)", 1)])
        self.assertEqual((result["answered"], result["priced"]), (2, 1))

    def test_cut_price_keeps_the_cheapest_and_its_source(self):
        def answer(model, text):
            return {"model_id": model, "status": "ok", "response_text": text,
                    "entities": [{"id": "1", "name": "가나"}]}
        result = genrank.summarize({"models": [{"model_id": "b", "name": "모델 B"}], "responses": [
            answer("a", "- 가나: 커트는 25,000원"), answer("b", "- 가나: 남성 커트는 20,000원")]})
        self.assertEqual(result["shops"][0]["quote"],
                         {"price": 20000, "name": "남성 커트", "from": False, "model": "모델 B"})

    def test_leaf_choice(self):
        with self.assertRaises(LookupError):
            genrank.find_leaf(client(FakeApi())[0], REGIONS, "nope")
        api = FakeApi(categories=[(200, {}, {"categories": [{"key": "other"}]})])
        with self.assertRaises(LookupError):
            genrank.find_leaf(client(api)[0], REGIONS)

    def test_rate_limit_waits(self):
        api = FakeApi(regions=[(429, {"Retry-After": "23"}, {"code": "RATE_LIMITED"}), (200, {}, None)])
        made, waits = client(api)
        self.assertEqual(len(made.get("/regions")["regions"]), len(REGIONS))
        self.assertEqual(waits, [23])

    def test_quota_stops_at_once(self):
        api = FakeApi(garam=[(429, {"Retry-After": "40000"}, {"code": "QUOTA_EXCEEDED"})])
        made, waits = client(api)
        with self.assertRaises(genrank.ApiError):
            genrank.collect(made, "live", log=lambda m: None)
        self.assertEqual(waits, [])

    def test_kept_answers_are_not_asked_again(self):
        with tempfile.TemporaryDirectory() as folder:
            first, second = FakeApi(), FakeApi()
            made = client(genrank.cached_transport(first, Path(folder)))[0]
            once = genrank.collect(made, "live", log=lambda m: None)
            self.assertEqual(made.calls, len(first.seen))
            made = client(genrank.cached_transport(second, Path(folder)))[0]
            self.assertEqual(genrank.collect(made, "live", log=lambda m: None), once)
            self.assertEqual((made.calls, second.seen), (0, []))

    def test_bad_key_stops(self):
        api = FakeApi(regions=[(401, {}, {"code": "UNAUTHORIZED"})])
        with self.assertRaises(genrank.ApiError):
            genrank.collect(client(api)[0], "live")

    def test_many_failures_stop(self):
        api = FakeApi(garam=[(503, {}, {"code": "UNAVAILABLE"})])
        with self.assertRaises(RuntimeError):  # 4곳 중 1곳
            genrank.collect(client(api)[0], "live", log=lambda m: None)

    def test_few_failures_are_marked(self):
        api = FakeApi(garam=[(404, {}, {"code": "NOT_FOUND"})])
        with mock.patch.object(genrank, "MAX_FAILED_SHARE", 0.5):
            data = genrank.collect(client(api)[0], "live", log=lambda m: None)
        self.assertEqual(next(r for r in data["regions"] if r["slug"] == "garam")["status"], "failed")

    def test_sample_has_the_same_shape(self):
        data = genrank.collect(client(sample.transport)[0], "sample", log=lambda m: None)
        measured = [r for r in data["regions"] if r["measured"]]
        self.assertEqual(len(measured), 73)
        self.assertEqual([r["slug"] for r in measured if r["status"] == "failed"], [sample.FAILED])
        for region in measured:
            self.assertTrue(all(s["name"].startswith("예시") for s in region.get("shops", [])))


class Transport(unittest.TestCase):
    def test_key_header_and_no_redirect(self):
        """로컬 서버로 실제 HTTP 전송을 시험한다. GenRank 는 부르지 않는다."""
        seen = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append((self.path, self.headers.get("Authorization")))
                self.send_response(301)
                self.send_header("Location", "/elsewhere")
                self.end_headers()
                self.wfile.write(b'{"code": "MOVED"}')

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with mock.patch.object(genrank, "BASE", f"http://127.0.0.1:{server.server_port}"):
                status, _, _ = genrank.http_transport("test-key")("/regions", {"language": "ko"})
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(status, 301)
        self.assertEqual(seen, [("/regions?language=ko", "Bearer test-key")])
