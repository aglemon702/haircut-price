// 화면과 따로 시험할 수 있는 계산들.

export const RANGES = {
  cut: { label: "커트", min: 3000, max: 40000, step: 1000, start: 15000 },
  perm: { label: "펌", min: 10000, max: 100000, step: 5000, start: 40000 },
  color: { label: "염색", min: 10000, max: 80000, step: 5000, start: 30000 },
};

export const won = (n) => `${Math.round(n).toLocaleString("ko-KR")}원`;

// 받침이 있으면 앞의 조사, 없으면 뒤의 조사를 붙인다.
export function josa(word, withFinal, without) {
  const code = word.charCodeAt(word.length - 1) - 0xac00;
  const final = code >= 0 && code <= 11171 && code % 28 > 0;
  return word + (final ? withFinal : without);
}

export function readState(query) {
  const params = new URLSearchParams(query);
  const kind = Object.hasOwn(RANGES, params.get("menu") ?? "") ? params.get("menu") : "cut";
  const { min, max, start } = RANGES[kind];
  const asked = Number(params.get("budget"));
  const budget = asked ? Math.min(max, Math.max(min, asked)) : start;
  return { kind, budget, region: params.get("r") || "" };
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

export function askText(kind, menu) {
  const what = RANGES[kind].label;
  if (menu?.quoted) {
    return `안녕하세요. AI 답에서 ${josa(menu.name, "이", "가")} ${won(menu.price)}이라고 봤는데, 맞나요? 할인 조건이나 추가 요금이 있으면 같이 알려 주세요.`;
  }
  return menu
    ? `안녕하세요. 공개된 가격표에서 ${menu.name} ${won(menu.price)}을 봤는데, 지금도 같은 가격인가요? 기장이나 추가 요금이 있으면 같이 알려 주세요.`
    : `안녕하세요. ${josa(what, "은", "는")} 얼마인가요? 기장이나 추가 요금이 있으면 같이 알려 주세요.`;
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
