import assert from "node:assert/strict";
import { test } from "node:test";
import {
  addDays, askText, calendar, isoDay, josa, pickNear, readState, searchPlaces, staleDays, yearly, yearlyText,
} from "../../static/lib.js";

test("주소에서 고른 값을 읽고 범위를 지킨다", () => {
  assert.deepEqual(readState("?menu=perm&budget=55000&r=seoul-mapo"),
    { kind: "perm", budget: 55000, region: "seoul-mapo" });
  assert.deepEqual(readState(""), { kind: "cut", budget: 15000, region: "" });
  assert.equal(readState("?menu=constructor&budget=abc").kind, "cut");
  assert.equal(readState("?budget=9999999").budget, 40000);
  assert.equal(readState("?budget=-5").budget, 3000);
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
  assert.match(askText("cut", { name: "커트(여)", price: 13000 }), /커트\(여\) 13,000원/);
  assert.match(askText("cut"), /커트는 얼마/);
  assert.match(askText("color"), /염색은 얼마/);
  assert.equal(josa("펌", "이", "가"), "펌이");
});

test("AI 답의 가격은 맞는지 묻는다", () => {
  assert.match(askText("cut", { name: "남성 커트", price: 20000, quoted: "가" }), /AI 답에서 남성 커트가 20,000원이라고 봤는데, 맞나요/);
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
