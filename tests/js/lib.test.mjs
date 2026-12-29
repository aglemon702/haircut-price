import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import {
  addDays, askText, calendar, crossing, grown, isoDay, makeCutter, nextVisit, pickNear, plainText, readBook, readPrice,
  searchPlaces, staleDays, yearly, yearlyText,
} from "../../static/lib.js";

const read = (path) => JSON.parse(readFileSync(new URL(path, import.meta.url), "utf-8"));

test("자를 말은 파이썬과 같은 표를 지킨다", () => {
  const { spans, pieces } = makeCutter(read("../../haircut/words.json"));
  for (const { text, cut, money = [] } of read("../words_cases.json")) {
    assert.deepEqual(spans(text).map((s) => text.slice(s.start, s.end)), cut, text);
    assert.deepEqual(pieces(text).filter((p) => p.money).map((p) => p.text), money, text);
    assert.equal(pieces(text).map((p) => p.text).join(""), text);
  }
});

test("붙여 넣은 글의 표시를 걷어 낸다", () => {
  assert.equal(plainText("## 제목\r\n**가나헤어**: [좋은 곳](https://a.kr/x) https://b.kr\n\n\n\n끝"), "제목\n가나헤어: 좋은 곳 \n\n끝");
});

test("들은 값을 여러 모양으로 읽는다", () => {
  for (const [text, value] of [["18,000", 18000], ["18000원", 18000], ["2만", 20000], ["1만 8천원", 18000], ["2.5만", 25000], ["8천", 8000]]) {
    assert.equal(readPrice(text), value, text);
  }
  for (const text of ["", "문의", "<b>", null, "123456789"]) assert.equal(readPrice(text), 0);
});

test("자란 길이와 다음 예약일", () => {
  const today = new Date(2026, 11, 30, 15);
  assert.deepEqual(grown("2026-11-30", today), { days: 30, cm: 1 });
  assert.deepEqual(grown("2026-12-30", today), { days: 0, cm: 0 });
  assert.equal(grown("2026-12-31", today), null);
  assert.equal(isoDay(nextVisit("2026-12-24", 5)), "2027-01-28");
});

test("망가진 저장 내용은 빈 것으로 읽는다", () => {
  const empty = { cut: "", weeks: 5, shops: [], week: "", region: "", seen: false };
  for (const raw of [null, "", "{", "[]", "3", '{"cut":"어제","weeks":900,"shops":"x"}']) assert.deepEqual(readBook(raw), empty, raw);
  const book = readBook('{"cut":"2026-12-01","weeks":4,"shops":[{"name":"가","where":"나","price":"18000"},{"price":1},null],"seen":true}');
  assert.deepEqual(book.shops, [{ name: "가", where: "나", price: 18000, day: "" }]);
  assert.equal(book.weeks, 4);
});

test("가위가 가닥을 지난 높이", () => {
  const strand = { x: 50, top: 10, bottom: 100 };
  assert.equal(crossing({ x: 0, y: 40 }, { x: 100, y: 60 }, strand), 50);
  assert.equal(crossing({ x: 0, y: 40 }, { x: 40, y: 40 }, strand), null);
  assert.equal(crossing({ x: 0, y: 150 }, { x: 100, y: 150 }, strand), null);
});

test("1년 차이", () => {
  assert.deepEqual(yearly(25000, 12000, 5), { visits: 10, difference: 130000 });
  assert.equal(yearly(0, 12000, 5), null);
  assert.equal(yearly(25000, 12000, 0), null);
  assert.match(yearlyText(25000, 12000, 5), /130,000원 덜/);
  assert.match(yearlyText(10000, 12000, 5), /20,000원 더/);
  assert.match(yearlyText(12000, 12000, 5), /같습니다/);
});

test("문의 문구", () => {
  assert.match(askText({ menu: { name: "커트(여)", price: 13000 } }), /커트\(여\) 13,000원/);
  assert.match(askText({ value: true }), /금액은 적혀 있지 않아.*커트는 얼마/);
  assert.doesNotMatch(askText(), /금액은/);
  assert.match(askText({ menu: { name: "남성 커트", price: 20000, quoted: "가" } }), /AI 답에서 남성 커트 20,000원이라고 봤는데, 맞나요/);
});

test("동네와 별칭 검색", () => {
  const places = [
    { slug: "mapo", name: "서울 마포구", words: ["마포구", "마포", "홍대"] },
    { slug: "bundang", name: "경기 성남시 분당구", words: ["성남시 분당구", "판교", "성남"] },
    { slug: "gangdong", name: "서울 강동구", words: ["강동구", "고덕"] },
    { slug: "pyeongtaek", name: "경기 평택시", words: ["평택시", "고덕"] },
  ];
  const slugs = (q) => searchPlaces(q, places).map((p) => p.slug);
  assert.deepEqual(slugs("홍대"), ["mapo"]);
  assert.deepEqual(slugs(" 판 교 "), ["bundang"]);
  assert.deepEqual(slugs("판교역"), ["bundang"]);
  assert.deepEqual(slugs("고덕"), ["gangdong", "pyeongtaek"]);
  assert.deepEqual(slugs("분당"), ["bundang"]);
  assert.deepEqual(slugs("없는동"), []);
  assert.deepEqual(slugs(""), []);
  assert.equal(searchPlaces("판교", places)[0].via, "판교");
});

test("가까운 동네는 순서를 지키고 동네마다 몇 곳씩만", () => {
  const row = (town, order, price) => ({ town, order, price });
  const rows = [row("가", 0, 9000), row("가", 1, 8000), row("가", 2, 7000), row("가", 3, 0), row("나", 4, 6000), row("나", 5, 20000)];
  assert.deepEqual(pickNear(rows, 10000, 2).map((r) => [r.town, r.price]), [["가", 7000], ["가", 8000], ["나", 6000]]);
  assert.deepEqual(pickNear(rows, 5000), []);
});

test("캘린더 파일", () => {
  const text = calendar({
    day: "2026-12-31", title: "가, 나; 다\\ 커트", place: "서울특별시 가람구 별빛로 1 ".repeat(5),
    stamp: new Date("2026-12-24T01:02:03.456Z"),
  });
  assert.match(text, /DTSTART;VALUE=DATE:20261231\r\n/);
  assert.match(text, /DTEND;VALUE=DATE:20270101\r\n/);
  assert.match(text, /DTSTAMP:20261224T010203Z\r\n/);
  assert.ok(text.includes("SUMMARY:가\\, 나\\; 다\\\\ 커트"));
  for (const line of text.split("\r\n")) assert.ok(new TextEncoder().encode(line).length <= 75);
  assert.ok(text.endsWith("END:VCALENDAR\r\n"));
});

test("날짜 더하기", () => {
  assert.equal(isoDay(addDays(new Date(2026, 11, 24), 35)), "2027-01-28");
});

test("오래된 자료", () => {
  assert.equal(staleDays("2026-12-20", new Date("2026-12-28T09:00:00+09:00")), 0);
  assert.equal(staleDays("2026-12-20", new Date("2027-01-10T09:00:00+09:00")), 21);
  assert.equal(staleDays("", new Date()), 0);
});
