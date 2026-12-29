import {
  RANGES, addDays, askText, calendar, isoDay, josa, pickNear, readState, searchPlaces, staleDays, won, yearlyText,
} from "./lib.js?v=236027a6f0";

const $ = (id) => document.getElementById(id);
const { root, home, sample } = document.body.dataset;
const atHome = home === "1";
const FIRST = 8;
const FEW = 3; // 예산 안 업소가 이보다 적으면 가까운 동네를 함께 보여 준다.
const SAVED = "haircut-price:saved";

const state = readState(location.search);
let expanded = false;
let picked = null;
let nearOrder = null;
let calledOrder = null;

function writeUrl() {
  const params = new URLSearchParams({ menu: state.kind, budget: state.budget });
  if (atHome) params.set("r", $("region").value);
  history.replaceState(null, "", `?${params}`);
}

function drawDots(id, prices) {
  const { min, max } = RANGES[state.kind];
  const stacks = new Map();
  for (const price of prices) {
    const at = Math.min(max, Math.max(min, price));
    stacks.set(at, (stacks.get(at) ?? 0) + 1);
  }
  const size = Math.min(9, 72 / Math.max(1, ...stacks.values()));
  const dots = [];
  for (const [price, count] of stacks) {
    for (let i = 0; i < count; i++) {
      const dot = document.createElement("i");
      dot.style.setProperty("--x", (price - min) / (max - min));
      dot.style.setProperty("--y", `${i * size}px`);
      dot.style.setProperty("--s", `${size - 1}px`);
      dot.classList.toggle("in", price <= state.budget);
      dots.push(dot);
    }
  }
  $(id).style.height = dots.length ? `${Math.max(...stacks.values()) * size + 6}px` : "0";
  $(id).replaceChildren(...dots);
}

function median(sorted) {
  const half = sorted.length >> 1;
  return sorted.length % 2 ? sorted[half] : (sorted[half - 1] + sorted[half]) / 2;
}

const priceOf = (row, kind) => Number(row.getAttribute(`data-${kind}`));

function fillStore(row, kind) {
  row.querySelector(".menu-name").textContent = row.getAttribute(`data-${kind}-name`);
  row.querySelector(".price strong").textContent = won(priceOf(row, kind));
}

function showStores() {
  const { kind, budget } = state;
  const { label } = RANGES[kind];
  const rows = [...document.querySelectorAll("#stores .store")];
  const priced = rows.filter((s) => priceOf(s, kind)).sort((a, b) => priceOf(a, kind) - priceOf(b, kind));
  const prices = priced.map((s) => priceOf(s, kind));
  const inside = priced.filter((s) => priceOf(s, kind) <= budget);
  const limit = expanded ? inside.length : FIRST;

  for (const row of rows) row.hidden = true;
  for (const row of priced) { fillStore(row, kind); row.parentNode.append(row); }
  for (const row of inside.slice(0, limit)) row.hidden = false;

  $("more").hidden = inside.length <= limit;
  $("more").textContent = `${inside.length - limit}곳 더 보기`;
  const strong = document.createElement("strong");
  strong.textContent = `${inside.length}곳`;
  $("count").replaceChildren(`${label} ${won(budget)} 안으로 `, strong, inside.length ? ", 싼 순서입니다." : "");

  const near = inside.length < FEW ? showNear() : 0;
  if ($("near")) $("near").hidden = !near;
  $("none").hidden = inside.length > 0;
  const why = prices.length
    ? `${won(budget)} 안에는 없습니다. 이 동네에서 ${josa(label, "이", "가")} 가장 싼 곳은 ${won(prices[0])}입니다.`
    : `이 동네에는 ${label} 가격이 공개된 착한가격업소가 없습니다.`;
  $("none").textContent = near ? `${why} 아래는 가까운 동네입니다.` : `${why} 예산이나 동네를 바꿔 보세요.`;
  return { prices, inside: inside.length };
}

function showNear() {
  const { kind, budget } = state;
  const rows = [...document.querySelectorAll("#near-stores .store")];
  nearOrder ??= new Map(rows.map((row, i) => [row, i]));
  for (const row of rows) row.hidden = true;
  const picked = pickNear(rows.map((row) => (
    { row, town: row.dataset.town, order: nearOrder.get(row), price: priceOf(row, kind) })), budget);
  for (const { row } of picked) { fillStore(row, kind); row.hidden = false; row.parentNode.append(row); }
  return picked.length;
}

function showCalled() {
  const { kind, budget } = state;
  const rows = [...document.querySelectorAll(".called")];
  calledOrder ??= new Map(rows.map((row, i) => [row, i]));
  const known = [];
  for (const row of rows) {
    const quoted = !priceOf(row, kind) && kind === "cut" && row.hasAttribute("data-quote");
    const key = quoted ? "quote" : kind;
    const price = priceOf(row, key);
    const cell = row.querySelector(".price strong");
    cell.className = price ? (quoted ? "quoted" : "") : "blank";
    cell.innerHTML = '<span class="sr">가격 모름</span>';
    if (price) cell.textContent = won(price);
    row.querySelector(".menu-name").textContent = price ? row.getAttribute(`data-${key}-name`) : "";
    const said = row.querySelector(".said");
    if (said) said.hidden = kind !== "cut";
    row.classList.toggle("over", price > budget);
    known.push({ row, price });
    if (quoted) known.at(-1).quoted = true;
  }
  // 예산 안의 가격이 적힌 곳, 예산을 넘는 곳, 가격을 모르는 곳 순서로 놓고 그 안에서는 많이 불린 순서다.
  const group = (k) => (k.price ? (k.price <= budget ? 0 : 1) : 2);
  known.sort((a, b) => group(a) - group(b) || calledOrder.get(a.row) - calledOrder.get(b.row));
  for (const { row } of known) row.parentNode.append(row);
  document.querySelectorAll(".ai .lead").forEach((lead) => {
    lead.hidden = (lead.dataset.for === "cut") !== (kind === "cut");
  });
  return { quotes: known.filter((k) => k.quoted).map((k) => k.price), total: rows.length };
}

function show() {
  const { label } = RANGES[state.kind];
  $("amount").textContent = won(state.budget);
  const { prices, inside } = showStores();
  const { quotes, total } = showCalled();
  document.querySelectorAll(".menus li").forEach((li) => {
    li.classList.toggle("on", li.dataset.kind === state.kind);
  });
  $("middle").textContent = [
    prices.length && `${$("result").dataset.place} ${label} 공개 가격의 가운데 값은 ${won(median(prices))}입니다.`,
    prices.length && "위의 점 하나가 공개 가격 한 곳입니다.",
    quotes.length && "아래의 고리는 AI 답에 적힌 가격입니다.",
    Math.max(0, ...prices, ...quotes) > RANGES[state.kind].max
      && `${won(RANGES[state.kind].max)}을 넘는 값은 오른쪽 끝에 모았습니다.`,
  ].filter(Boolean).join(" ");
  drawDots("dots", prices);
  drawDots("dots-ai", quotes);
  const [open, ai] = document.querySelectorAll("#switch b");
  open.textContent = `${inside}곳`;
  ai.textContent = `${total}곳`;
}

function setView(view) {
  document.body.dataset.view = view;
  document.querySelectorAll("#switch button").forEach((b) => {
    b.setAttribute("aria-pressed", String(b.dataset.view === view));
  });
}

function setKind(kind) {
  const range = RANGES[kind];
  Object.assign($("budget"), { min: range.min, max: range.max, step: range.step });
  $("budget").value = state.budget;
  state.budget = Number($("budget").value);
  $("kind").value = kind;
}

function checkWeek() {
  const days = sample === "1" ? 0 : staleDays($("result").dataset.week, new Date());
  $("stale").hidden = !days;
  $("stale").textContent = days
    ? `자료를 새로 받지 못하고 있습니다. AI가 부른 미용실은 ${days}일 전 자료입니다.` : "";
}

let asked = 0;
async function changeRegion(slug) {
  const query = new URLSearchParams({ menu: state.kind, budget: state.budget });
  if (!atHome) {
    location.href = `${root}${slug}/?${query}`;
    return;
  }
  const turn = ++asked;
  $("load-error").hidden = true;
  $("result").setAttribute("aria-busy", "true");
  try {
    const response = await fetch(`${root}${slug}/`);
    if (!response.ok) throw new Error(String(response.status));
    const next = new DOMParser().parseFromString(await response.text(), "text/html");
    if (turn !== asked) return;
    $("result").replaceWith(document.adoptNode(next.getElementById("result")));
    expanded = false;
    picked = nearOrder = calledOrder = null;
    $("picked").hidden = true;
    writeUrl();
    checkWeek();
    show();
  } catch {
    if (turn !== asked) return;
    $("result").removeAttribute("aria-busy");
    $("region").value = $("result").dataset.slug;
    $("load-error").hidden = false;
    $("load-error").textContent = "동네 자료를 불러오지 못했습니다. 연결을 확인하고 다시 골라 주세요.";
  }
}

// 고른 곳 -------------------------------------------------------------

function updateYearly() {
  const value = (id) => Number($(id).value);
  $("yearly").textContent = yearlyText(value("now"), value("then"), value("weeks"));
}

const menuText = (m) => `${m.name} ${won(m.price)}${m.quoted ? ` (${m.quoted} 답, 확인 안 됨)` : ""}`;

function pick(shop) {
  picked = shop;
  const menu = shop.prices[state.kind];
  $("picked").hidden = false;
  $("picked-name").textContent = shop.name;
  $("picked-info").textContent = [
    shop.where, menu ? menuText(menu) : `${RANGES[state.kind].label} 가격 모름`,
  ].join(", ");
  $("ask-text").textContent = askText(state.kind, menu);
  $("then").value = menu ? menu.price : "";
  $("next").value = isoDay(addDays(new Date(), Number($("weeks").value || 5) * 7));
  $("said").textContent = "";
  updateYearly();
  $("picked").scrollIntoView({ block: "start" });
  $("picked-title").tabIndex = -1;
  $("picked-title").focus({ preventScroll: true });
}

function say(text) { $("said").textContent = text; }

async function copyAsk() {
  try {
    await navigator.clipboard.writeText($("ask-text").textContent);
    say("문구를 복사했습니다.");
  } catch {
    getSelection().selectAllChildren($("ask-text"));
    say("복사하지 못해 문구를 선택해 두었습니다. 직접 복사해 주세요.");
  }
}

function downloadCalendar() {
  const day = $("next").value;
  if (!day) { say("날짜를 먼저 골라 주세요."); return; }
  const text = calendar({
    day, title: `${picked.name} ${RANGES[state.kind].label}`,
    place: picked.address || picked.where, stamp: new Date(),
  });
  const url = URL.createObjectURL(new Blob([text], { type: "text/calendar" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: "next-haircut.ics" });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  say("캘린더 파일을 만들었습니다.");
}

function readSaved() {
  try {
    const list = JSON.parse(localStorage.getItem(SAVED) ?? "[]");
    return Array.isArray(list) ? list.filter((s) => s?.name && s.prices) : [];
  } catch { return []; }
}

const sameShop = (a, b) => a.name === b.name && a.where === b.where && a.address === b.address;

function writeSaved(list) {
  try {
    localStorage.setItem(SAVED, JSON.stringify(list));
  } catch {
    say("이 브라우저에서는 저장할 수 없습니다.");
    return false;
  }
  drawSaved();
  return true;
}

function button(text, label, onClick) {
  const node = Object.assign(document.createElement("button"), { type: "button", textContent: text });
  node.setAttribute("aria-label", label);
  node.addEventListener("click", onClick);
  return node;
}

function drawSaved() {
  const list = readSaved();
  $("saved").hidden = !list.length;
  $("saved-list").replaceChildren(...list.map((shop) => {
    const row = document.createElement("li");
    const text = document.createElement("span");
    const prices = Object.values(shop.prices).map(menuText).join(", ");
    text.textContent = `${shop.name}, ${shop.where}. ${prices || "가격 모름"}`;
    row.append(text,
      button("열기", `${shop.name} 열기`, () => pick(shop)),
      button("지우기", `${shop.name} 지우기`, () => writeSaved(readSaved().filter((s) => !sameShop(s, shop)))));
    return row;
  }));
}

// 동네 찾기 -----------------------------------------------------------

const places = JSON.parse($("index").textContent);

function drawFound() {
  const query = $("find").value.trim();
  const found = searchPlaces(query, places);
  $("found").hidden = !found.length;
  $("found").replaceChildren(...found.map(({ slug, name, via }) => {
    const row = document.createElement("li");
    const text = name.includes(via) ? name : `${name} (${via})`;
    row.append(button(text, `${text} 보기`, () => choosePlace(slug)));
    return row;
  }));
  $("find-none").hidden = !query || found.length > 0;
  $("find-none").textContent = `아직 요금표가 없는 동네입니다. 지금은 ${places.length}개 동네가 있습니다.`;
}

function choosePlace(slug) {
  $("find").value = "";
  drawFound();
  $("region").value = slug;
  $("region").focus();
  if (slug !== $("result").dataset.slug) changeRegion(slug);
}

// 연결 ----------------------------------------------------------------

$("ask").addEventListener("submit", (event) => event.preventDefault());
$("find").addEventListener("input", drawFound);
$("find").addEventListener("keydown", (event) => {
  // 한글을 조합하는 중의 엔터는 글자를 확정하는 것이라 고르지 않는다.
  if (event.key !== "Enter" || event.isComposing) return;
  event.preventDefault();
  $("found").querySelector("button")?.click();
});
$("switch").addEventListener("click", (event) => {
  const chosen = event.target.closest("button");
  if (!chosen) return;
  setView(chosen.dataset.view);
  const boards = $("switch").parentNode;
  if (boards.getBoundingClientRect().top < 0) boards.scrollIntoView();
});
$("region").addEventListener("change", (event) => changeRegion(event.target.value));
$("kind").addEventListener("change", (event) => {
  state.kind = event.target.value;
  state.budget = RANGES[state.kind].start;
  expanded = false;
  setKind(state.kind);
  writeUrl();
  show();
});
$("budget").addEventListener("input", (event) => {
  state.budget = Number(event.target.value);
  expanded = false;
  show();
});
$("budget").addEventListener("change", writeUrl);
document.addEventListener("click", (event) => {
  const chosen = event.target.closest(".pick");
  if (chosen) pick(JSON.parse(chosen.dataset.shop));
  if (event.target.id === "more") { expanded = true; show(); }
});
for (const id of ["now", "then", "weeks"]) $(id).addEventListener("input", updateYearly);
$("weeks").addEventListener("input", () => {
  const weeks = Number($("weeks").value);
  if (weeks >= 1 && weeks <= 52) $("next").value = isoDay(addDays(new Date(), weeks * 7));
});
$("copy").addEventListener("click", copyAsk);
$("calendar").addEventListener("click", downloadCalendar);
$("save").addEventListener("click", () => {
  const list = readSaved().filter((s) => !sameShop(s, picked));
  if (writeSaved([picked, ...list])) say("저장했습니다.");
});

document.documentElement.classList.add("js");
setView("open");
setKind(state.kind);
checkWeek();
show();
drawSaved();
const known = [...$("region").options].some((o) => o.value === state.region);
if (atHome && known && state.region !== $("result").dataset.slug) {
  $("region").value = state.region;
  changeRegion(state.region);
} else {
  // 뒤로 가기로 돌아오면 브라우저가 예전 선택을 되살리므로 화면의 동네에 맞춘다.
  $("region").value = $("result").dataset.slug;
}
