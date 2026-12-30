// 화면과 따로 시험할 수 있는 계산들.

export const won = (n) => `${Math.round(n).toLocaleString("ko-KR")}원`;

// 받침이 있으면 앞의 조사, 없으면 뒤의 조사를 붙인다.
export function josa(word, withFinal, without) {
  const code = word.charCodeAt(word.length - 1) - 0xac00;
  const final = code >= 0 && code <= 11171 && code % 28 > 0;
  return word + (final ? withFinal : without);
}

// 자를 말 찾기. haircut/words.py 의 spans 와 같은 일을 한다. rules 는 haircut/words.json 이다.
export function makeCutter(rules) {
  const all = (p) => new RegExp(p, "g");
  const money = all(rules.money.join("|"));
  const keep = [money, ...rules.keep.map(all)];
  const not = new RegExp(rules.not);
  const cuts = ["value", "praise"].flatMap((kind) => rules[kind].map((p) => (
    { kind, head: p.startsWith("="), pattern: all(p.replace(/^=/, "")) })));
  const letter = /[가-힣A-Za-z0-9]/;

  function spans(text) {
    const kept = keep.flatMap((p) => [...text.matchAll(p)].map((m) => [m.index, m.index + m[0].length]));
    const found = [];
    for (const { kind, head, pattern } of cuts) {
      for (const m of text.matchAll(pattern)) {
        let start = m.index;
        const end = start + m[0].length;
        if (head && start && letter.test(text[start - 1])) continue;
        while (start && letter.test(text[start - 1])) start--;
        const after = text.slice(end);
        if (not.test(after) || (/지$/.test(text.slice(start, end)) && after.trimStart().startsWith("않"))) continue;
        if (kept.some(([a, b]) => start < b && a < end)) continue;
        found.push({ start, end, kind });
      }
    }
    found.sort((a, b) => a.start - b.start || b.end - a.end);
    const out = [];
    for (const span of found) {
      const last = out.at(-1);
      if (last && span.start < last.end) last.end = Math.max(last.end, span.end);
      else out.push({ ...span });
    }
    return out;
  }

  function pieces(text) {
    const out = [];
    let at = 0;
    const plain = (part) => {
      let from = 0;
      for (const m of part.matchAll(money)) {
        if (m.index > from) out.push({ text: part.slice(from, m.index) });
        out.push({ text: m[0], money: true });
        from = m.index + m[0].length;
      }
      if (from < part.length) out.push({ text: part.slice(from) });
    };
    for (const { start, end, kind } of spans(text)) {
      plain(text.slice(at, start));
      out.push({ text: text.slice(start, end), kind });
      at = end;
    }
    plain(text.slice(at));
    return out;
  }
  return { spans, pieces };
}

// 붙여 넣은 답에서 별표, 제목 표시, 링크 주소를 걷어 낸다.
export function plainText(text) {
  return text.replace(/\r/g, "").replace(/\[([^\]]*)\]\([^)]*\)/g, "$1").replace(/https?:\/\/\S+/g, "")
    .replace(/^[ \t]*#+[ \t]*/gm, "").replace(/[*_`]+/g, "").replace(/\n{3,}/g, "\n\n").trim();
}

export function yearly(now, then, weeks) {
  if (!(now > 0) || !(then > 0) || !(weeks >= 1)) return null;
  const visits = Math.round(52 / weeks);
  return { visits, difference: (now - then) * visits };
}

export function yearlyText(now, then, weeks) {
  const r = yearly(now, then, weeks);
  if (!r) return "지금 내는 값을 적으면 1년 차이를 계산합니다.";
  const often = `1년에 ${r.visits}번 가면`;
  if (r.difference === 0) return `${often} 드는 돈이 같습니다.`;
  return `${often} ${won(Math.abs(r.difference))} ${r.difference > 0 ? "덜" : "더"} 듭니다.`;
}

const ASK_MORE = "기장이나 추가 요금이 있으면 같이 알려 주세요.";

// menu: 이미 아는 값. value: 값이 괜찮다는 말만 있고 금액이 없던 가게인지.
export function askText({ menu, value } = {}) {
  if (menu?.quoted) {
    return `안녕하세요. AI 답에서 ${menu.name} ${won(menu.price)}이라고 봤는데, 맞나요? ${ASK_MORE}`;
  }
  if (menu) {
    return `안녕하세요. 공개된 가격표에서 ${menu.name} ${won(menu.price)}을 봤는데, 지금도 같은 가격인가요? ${ASK_MORE}`;
  }
  const why = value ? "값이 괜찮다고 소개받았는데 금액은 적혀 있지 않아 여쭤봅니다." : "추천을 받고 예약하기 전에 여쭤봅니다.";
  return `안녕하세요. ${why} 커트는 얼마인가요? ${ASK_MORE}`;
}

// "18,000", "1만 8천원", "2만5천" 을 숫자로 읽는다. 읽지 못하면 0.
export function readPrice(text) {
  const s = String(text ?? "").replace(/[\s,원]/g, "");
  if (/^\d{1,7}$/.test(s)) return Number(s);
  const m = /^(?:(\d+(?:\.\d+)?)만)?(?:(\d)천)?(\d{0,4})$/.exec(s);
  if (!m || !(m[1] || m[2])) return 0;
  return Math.round(Number(m[1] ?? 0) * 10000) + Number(m[2] ?? 0) * 1000 + Number(m[3] || 0);
}

// 자른 날부터 자란 길이. 머리카락은 한 달에 1cm 쯤 자란다고 어림한다.
export function grown(cutDay, today) {
  const [y, m, d] = cutDay.split("-").map(Number);
  const start = new Date(y, m - 1, d);
  const days = Math.round((new Date(today.getFullYear(), today.getMonth(), today.getDate()) - start) / 86400000);
  return days >= 0 ? { days, cm: Math.round(days / 3) / 10 } : null;
}

export function nextVisit(cutDay, weeks) {
  const [y, m, d] = cutDay.split("-").map(Number);
  return addDays(new Date(y, m - 1, d), weeks * 7);
}

const DAY = /^\d{4}-\d\d-\d\d$/;

// 기기에 적어 둔 것을 읽는다. 모양이 다르면 그 칸만 비운다.
export function readBook(raw) {
  let book;
  try { book = JSON.parse(raw ?? "null"); } catch { book = null; }
  if (!book || typeof book !== "object") book = {};
  const weeks = Number(book.weeks);
  return {
    cut: DAY.test(book.cut) ? book.cut : "",
    weeks: weeks >= 1 && weeks <= 52 ? weeks : 5,
    shops: (Array.isArray(book.shops) ? book.shops : []).filter((s) => typeof s?.name === "string" && s.name)
      .map((s) => ({ name: s.name, where: String(s.where ?? ""), price: Number(s.price) || 0, day: DAY.test(s.day) ? s.day : "" })),
    week: DAY.test(book.week) ? book.week : "",
    region: typeof book.region === "string" ? book.region : "",
    seen: book.seen === true,
  };
}

// 두 점을 잇는 선이 세로로 늘어진 가닥을 지나는 높이. 지나지 않으면 null.
export function crossing(from, to, strand) {
  const { x, top, bottom } = strand;
  if ((from.x - x) * (to.x - x) > 0) return null;
  const y = from.x === to.x ? to.y : from.y + (to.y - from.y) * ((x - from.x) / (to.x - from.x));
  return y >= top && y <= bottom ? y : null;
}

const squeeze = (s) => s.normalize("NFC").toLowerCase().replace(/[\s·,.-]/g, "");

// 동네 이름이나 별칭으로 찾는다. 똑같은 이름, 앞이 같은 이름, 들어 있는 이름 순서다.
export function searchPlaces(query, places, limit = 6) {
  const q = squeeze(query);
  if (!q) return [];
  const found = [];
  places.forEach((place, order) => {
    let best = null;
    for (const word of [place.name, ...place.words]) {
      const w = squeeze(word);
      const rank = w === q ? 0 : w.startsWith(q) ? 1 : w.includes(q) ? 2 : w.length > 1 && q.startsWith(w) ? 3 : 9;
      if (rank < 9 && (!best || rank < best.rank)) best = { rank, word };
    }
    if (best) found.push({ slug: place.slug, name: place.name, via: best.word, rank: best.rank, order });
  });
  found.sort((a, b) => a.rank - b.rank || a.order - b.order);
  return found.slice(0, limit).map(({ slug, name, via }) => ({ slug, name, via }));
}

// 가까운 동네 순서를 지키며 동네마다 몇 곳씩만 고른다. rows 는 가까운 순서다.
export function pickNear(rows, budget, perTown = 3) {
  const count = new Map();
  return rows.filter((r) => r.price > 0 && r.price <= budget)
    .sort((a, b) => a.town === b.town ? a.price - b.price : a.order - b.order)
    .filter((r) => {
      count.set(r.town, (count.get(r.town) ?? 0) + 1);
      return count.get(r.town) <= perTown;
    });
}

const pad = (n) => String(n).padStart(2, "0");
export const isoDay = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

export function addDays(date, days) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
}

const icsText = (s) => s.replace(/\\/g, "\\\\").replace(/\r?\n/g, "\\n").replace(/([,;])/g, "\\$1");

// 달력 규격은 한 줄을 75바이트까지로 정한다. 한글이 잘리지 않게 글자 단위로 접는다.
function fold(line) {
  const size = (s) => new TextEncoder().encode(s).length;
  const lines = [""];
  for (const ch of line) {
    if (size(lines.at(-1) + ch) > 74) lines.push(" ");
    lines[lines.length - 1] += ch;
  }
  return lines.join("\r\n");
}

export function calendar({ day, title, place, stamp }) {
  const [y, m, d] = day.split("-").map(Number);
  const compact = (iso) => iso.replaceAll("-", "");
  const end = isoDay(new Date(y, m - 1, d + 1));
  return [
    "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//haircut-price//KO", "BEGIN:VEVENT",
    `UID:${compact(day)}-${stamp.getTime()}@haircut-price`,
    `DTSTAMP:${stamp.toISOString().replace(/[-:]|\.\d+/g, "")}`,
    `DTSTART;VALUE=DATE:${compact(day)}`, `DTEND;VALUE=DATE:${compact(end)}`,
    `SUMMARY:${icsText(title)}`, `LOCATION:${icsText(place)}`,
    "END:VEVENT", "END:VCALENDAR", "",
  ].map(fold).join("\r\n");
}

// 측정 주가 보름 넘게 지났으면 매주 갱신이 실패한 것이다.
export function staleDays(week, today) {
  if (!week) return 0;
  const days = Math.floor((today - new Date(`${week}T00:00:00+09:00`)) / 86400000);
  return days > 15 ? days : 0;
}
