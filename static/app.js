import {
  addDays, askText, calendar, grown, isoDay, makeCutter, nextVisit, pickNear, plainText, readBook, readPrice,
  searchPlaces, staleDays, won, yearlyText,
} from "./lib.js?v=2cf5eb743c";
import { Stage } from "./stage.js?v=2cf5eb743c";
import rules from "./words.js?v=2cf5eb743c";

const $ = (id) => document.getElementById(id);
const ROOT = new URL(document.body.dataset.root, location.href);
const HOME = location.pathname === ROOT.pathname;
const BOOK = "haircut-price:book";
const FIRST = 5; // 처음에 펼치는 업소 수
const FEW = 3; // 예산 안 업소가 이보다 적으면 가까운 동네를 함께 보여 준다.
const SLOW = 3000, GIVE_UP = 20000;
const places = JSON.parse($("index").textContent);
const { pieces } = makeCutter(rules);

// 이 기기에 적어 둔 것 --------------------------------------------------

let canSave = true;
let book = readBook(null);
try { book = readBook(localStorage.getItem(BOOK)); } catch { canSave = false; }

function saveBook(change) {
  Object.assign(book, change);
  try { localStorage.setItem(BOOK, JSON.stringify(book)); } catch { canSave = false; }
  drawBook();
  return canSave;
}

const sameShop = (a, b) => a.name === b.name && a.where === b.where;

function noteShop(shop, price) {
  const old = book.shops.find((s) => sameShop(s, shop));
  const entry = { name: shop.name, where: shop.where, day: isoDay(new Date()), price: price ?? old?.price ?? 0 };
  return saveBook({ shops: [entry, ...book.shops.filter((s) => !sameShop(s, shop))].slice(0, 30) });
}

const shortDay = (date) => `${date.getMonth() + 1}월\u00a0${date.getDate()}일`;
const paragraph = (text, className = "") => Object.assign(document.createElement("p"), { textContent: text, className });

// 다시 왔을 때 맨 위에 보이는 것
function drawReturn(week) {
  const box = $("return"), lines = [], today = new Date();
  const hair = book.cut && grown(book.cut, today);
  if (hair) {
    const next = nextVisit(book.cut, book.weeks);
    const away = Math.ceil((next - today) / 86400000);
    lines.push(paragraph(`자른 지 ${hair.days}일, 약 ${hair.cm}cm 자랐습니다.`, "grown"));
    lines.push(paragraph(`한 달 1cm로 어림. 다음 예약일은 ${shortDay(next)}${away < 0 ? "이었습니다" : "입니다"}.`));
  }
  const fresh = week && `${shortDay(new Date(`${week}T00:00`))} 주의 새 문장입니다.`;
  if (book.shops.length) {
    // 새 문장 알림과 한 줄에 둔다. 들은 값은 아래 '물어본 가게'에 그대로 있다.
    const heard = fresh || book.shops.slice(0, 2).map((s) => `${s.name} ${s.price ? won(s.price) : "답 기다리는 중"}`).join(", ");
    const link = Object.assign(document.createElement("a"), { href: "#book", textContent: `물어본 가게 ${book.shops.length}곳` });
    const line = paragraph("");
    line.append(link, ` ${heard}`);
    lines.push(line);
  } else if (fresh) lines.push(paragraph(fresh));
  box.hidden = !lines.length;
  document.body.classList.toggle("back", lines.length > 0);
  box.replaceChildren(...lines);
  box.style.setProperty("--grown", hair ? `${Math.min(1, Math.max(0.15, hair.cm))}cm` : "0cm");
}

function drawBook() {
  $("asked").hidden = !book.shops.length;
  $("asked-list").replaceChildren(...book.shops.map((shop) => {
    const row = document.createElement("li"), label = document.createElement("label"), input = document.createElement("input");
    label.append(`${shop.name} `, Object.assign(document.createElement("small"), { textContent: shop.where }));
    Object.assign(input, { type: "text", inputMode: "numeric", value: shop.price ? shop.price.toLocaleString("ko-KR") : "", placeholder: "들은 값" });
    input.id = `heard-${book.shops.indexOf(shop)}`;
    label.htmlFor = input.id;
    input.addEventListener("change", () => noteShop(shop, readPrice(input.value)));
    const drop = Object.assign(document.createElement("button"), { type: "button", textContent: "지우기" });
    drop.setAttribute("aria-label", `${shop.name} 지우기`);
    drop.addEventListener("click", () => saveBook({ shops: book.shops.filter((s) => !sameShop(s, shop)) }));
    const field = document.createElement("span");
    field.append(input, " 원");
    row.append(label, field, drop);
    return row;
  }));
}

async function copy(text, say) {
  try {
    await navigator.clipboard.writeText(text);
    say("문구를 복사했습니다. 가게 채팅이나 문자에 붙여 넣으세요.");
    return true;
  } catch {
    say(`복사하지 못했습니다. 이 문구를 직접 보내세요: ${text}`);
    return false;
  }
}

// 말 자르기 -------------------------------------------------------------

let stage = null, current = null;

const scenes = () => [...$("result").querySelectorAll(".scene")];
const say = (text) => { $("said").textContent = text; };

function openScene(index, { demo = false } = {}) {
  stage?.close();
  stage = null;
  const all = scenes(), scene = all[index];
  $("tray").hidden = !scene;
  if (!scene) { showNext(-1); return; }
  all.forEach((s, i) => { s.hidden = i !== index; });
  scene.classList.remove("trimmed");
  scene.querySelectorAll(".w").forEach((w) => { w.classList.remove("gone"); w.disabled = false; });
  const shop = JSON.parse(scene.dataset.shop);
  current = { index, shop, value: Boolean(scene.querySelector('.w[data-kind="value"]')),
    money: Boolean(scene.querySelector(".won")) };
  $("before").hidden = false;
  $("after").hidden = true;
  $("map").href = `https://map.naver.com/p/search/${encodeURIComponent(`${shop.where} ${shop.name}`)}`;
  say("");
  const count = scene.querySelectorAll(".w").length;
  $("left").textContent = `자를 말 ${count}개. 문지르거나 눌러서 자르세요.`;
  stage = new Stage(scene, { onCut: (word, left) => { if (left) $("left").textContent = `“${word}” 잘랐습니다. ${left}개 남았습니다.`; }, onDone: showLeft });
  showNext(index);
  if (demo) {
    const mine = stage;
    setTimeout(() => { if (mine === stage && !document.hidden) { mine.demo(); saveBook({ seen: true }); } }, 900);
  }
}

function showLeft(focus) {
  const { shop } = current, known = book.shops.find((s) => sameShop(s, shop));
  $("before").hidden = true;
  $("after").hidden = false;
  $("heard").value = known?.price ? known.price.toLocaleString("ko-KR") : "";
  const quote = shop.quote;
  $("hint").replaceChildren();
  if (quote) {
    const price = Object.assign(document.createElement("b"), { className: "won", textContent: `${won(quote.price)}${quote.from ? "부터" : ""}` });
    $("hint").append(`${quote.model} 답에 ${quote.name} `, price, "이라고 적혀 있습니다. 확인 안 된 값입니다.");
  } else if (current.money) {
    $("hint").textContent = "집게로 집은 금액은 AI 답에 적힌 것이고 확인 안 된 값입니다. 지금 커트 값을 물어보세요.";
  } else {
    $("hint").textContent = "남은 말에는 커트 값이 없습니다. 물어보고 들은 값을 적어 두세요.";
  }
  if (focus) $("copy").focus({ preventScroll: true });
}

const askNow = () => askText({ menu: current.shop.quote ? { ...current.shop.quote, quoted: current.shop.quote.model } : null, value: current.value && !current.money });

function nextPlace() {
  const at = places.findIndex((p) => p.slug === $("result").dataset.slug);
  for (let i = 1; i < places.length; i++) {
    const place = places[(at + i) % places.length];
    if (place.has) return place;
  }
  return null;
}

function showNext(index) {
  const more = index >= 0 && index + 1 < scenes().length, place = nextPlace();
  $("next").hidden = !more && !place;
  $("next").textContent = more ? "다음 문장" : `${place?.name} 문장`;
  $("next").onclick = () => {
    if (more) openScene(index + 1);
    else changeRegion(place.slug);
  };
}

// 예산 안의 곳 ------------------------------------------------------------

let budget = 15000, expanded = false, picked = null;
const priceOf = (row) => Number(row.dataset.cut);

function showStores() {
  const rows = [...document.querySelectorAll("#stores .store")];
  const inside = rows.filter((row) => priceOf(row) <= budget);
  const limit = expanded ? inside.length : FIRST;
  for (const row of rows) row.hidden = true;
  for (const row of inside.slice(0, limit)) row.hidden = false;
  $("amount").textContent = won(budget);
  $("more").hidden = inside.length <= limit;
  $("more").textContent = `${inside.length - limit}곳 더 보기`;
  const nearRows = [...document.querySelectorAll("#near-stores .store")];
  for (const row of nearRows) row.hidden = true;
  const near = inside.length < FEW ? pickNear(nearRows.map((row, order) => ({ row, town: row.dataset.town, order, price: priceOf(row) })), budget) : [];
  for (const { row } of near) row.hidden = false;
  $("near").hidden = !near.length;
  $("count").textContent = inside.length ? `${won(budget)} 안으로 ${inside.length}곳, 싼 순서입니다.`
    : rows.length ? `${won(budget)} 안에는 없습니다. 이 동네에서 가장 싼 커트는 ${won(priceOf(rows[0]))}입니다.`
      : "이 동네에는 커트 값이 공개된 착한가격업소가 없습니다.";
}

function yearly() {
  $("yearly").textContent = yearlyText(readPrice($("now").value), picked?.menu?.price, Number($("weeks").value) || 5);
}

function pick(shop) {
  picked = shop;
  $("picked").hidden = false;
  $("picked-title").textContent = shop.name;
  const { menu } = shop;
  $("picked-info").textContent = `${shop.where}, ${menu ? `${menu.name} ${won(menu.price)}${menu.quoted ? ` (${menu.quoted} 답, 확인 안 됨)` : ""}` : "커트 값 모름"}`;
  $("ask-text").textContent = askText({ menu });
  $("now").closest(".fields").hidden = $("yearly").hidden = !menu;
  $("picked-said").textContent = "";
  yearly();
  $("picked").scrollIntoView({ block: "start" });
  $("picked-title").focus({ preventScroll: true });
}

// 동네 바꾸기 ------------------------------------------------------------

function notice(text, retry) {
  $("notice").hidden = !text;
  $("notice-text").textContent = text ?? "";
  $("retry").onclick = retry ?? null;
  $("retry").hidden = !retry;
}

class LoadError extends Error {}

async function readPlace(slug, signal) {
  const response = await fetch(new URL(`${slug}/`, ROOT), { signal });
  if (response.status === 404) throw new LoadError("아직 없는 동네입니다. 다른 동네를 골라 주세요.");
  if (!response.ok) throw new LoadError("서버가 자료를 내주지 못했습니다. 잠시 뒤에 다시 시도해 주세요.");
  const page = new DOMParser().parseFromString(await response.text(), "text/html");
  const result = page.getElementById("result");
  if (!result) throw new LoadError("받은 자료가 비어 있습니다. 다시 시도해 주세요.");
  return result;
}

let loading = null;
async function changeRegion(slug, { push = true } = {}) {
  loading?.abort();
  const job = loading = new AbortController();
  const again = () => changeRegion(slug, { push });
  const name = places.find((p) => p.slug === slug)?.name ?? "고른 동네";
  notice();
  $("region").value = slug;
  $("result").setAttribute("aria-busy", "true");
  const slow = setTimeout(() => notice(`응답이 늦습니다. ${name} 자료를 아직 받는 중입니다.`, again), SLOW);
  let late = false;
  const giveUp = setTimeout(() => { late = true; job.abort(); }, GIVE_UP);
  try {
    const result = await readPlace(slug, job.signal);
    if (job !== loading) return;
    notice();
    $("result").replaceWith(document.adoptNode(result));
    document.title = result.dataset.title;
    if (push) history.pushState({ slug }, "", new URL(`${slug}/`, ROOT));
    $("h-place").textContent = `${result.dataset.place} `;
    saveBook({ region: slug });
    start();
    if (scrollY > 200) scrollTo({ top: 0 });
  } catch (error) {
    if (job !== loading) return;
    $("result").removeAttribute("aria-busy");
    $("region").value = $("result").dataset.slug;
    notice(late ? `20초를 기다려도 ${name} 자료가 오지 않았습니다.`
      : error instanceof LoadError ? error.message
        : navigator.onLine ? `${name} 자료를 받다가 끊겼습니다.` : "인터넷 연결이 끊겨 있습니다. 연결한 뒤 다시 시도해 주세요.", again);
  } finally {
    clearTimeout(slow);
    clearTimeout(giveUp);
  }
}

function start({ demo = false } = {}) {
  expanded = false;
  picked = null;
  $("picked").hidden = true;
  openScene(0, { demo });
  $("budget").value = budget;
  showStores();
  const { week } = $("result").dataset;
  const days = document.querySelector(".sample-banner") ? 0 : staleDays(week, new Date());
  if (days) notice(`새 자료를 받지 못하고 있습니다. 지금 문장은 ${days}일 전에 잰 것입니다.`);
}

function drawFound() {
  const query = $("find").value.trim(), found = searchPlaces(query, places);
  $("found").hidden = !found.length;
  $("found").replaceChildren(...found.map(({ slug, name, via }) => {
    const row = document.createElement("li");
    const button = Object.assign(document.createElement("button"), { type: "button", textContent: name.includes(via) ? name : `${name} (${via})` });
    button.addEventListener("click", () => { openFind(false); changeRegion(slug); });
    row.append(button);
    return row;
  }));
  $("find-none").textContent = query && !found.length ? `“${query}”이라는 동네는 아직 없습니다. 지금은 ${places.length}개 동네가 있습니다.` : "";
}

function openFind(open) {
  $("find-box").hidden = !open;
  $("find-open").setAttribute("aria-expanded", String(open));
  if (open) $("find").focus(); else { $("find").value = ""; drawFound(); }
}

// 붙여 넣은 답 -----------------------------------------------------------

let pasteStage = null;
const pasteSay = (text) => { $("paste-said").textContent = text; };

function cutPaste() {
  pasteStage?.close();
  pasteStage = null;
  const text = plainText($("paste").value);
  $("paste-out").hidden = $("paste-all").hidden = $("paste-copy").hidden = true;
  if (!text) { pasteSay("붙여 넣은 글이 없습니다. AI에게 받은 답을 먼저 넣어 주세요."); return; }
  const parts = pieces(text), count = parts.filter((p) => p.kind).length, prices = parts.filter((p) => p.money);
  const money = prices.length ? `금액은 ${prices.length}군데 있습니다.` : "금액은 하나도 없습니다.";
  const scene = $("paste-out").querySelector(".scene");
  scene.classList.remove("trimmed");
  scene.querySelector("p").replaceChildren(...parts.flatMap((part, i) => {
    if (part.kind) {
      const word = Object.assign(document.createElement("button"), { type: "button", className: "w", textContent: part.text });
      word.dataset.kind = part.kind;
      return word;
    }
    if (part.money) return Object.assign(document.createElement("b"), { className: "won", textContent: part.text });
    const stop = parts[i - 1]?.kind ? /^[.,!]+/.exec(part.text)?.[0] : "";
    return stop ? [Object.assign(document.createElement("span"), { className: "stop", textContent: stop }), part.text.slice(stop.length)] : part.text;
  }));
  $("paste-out").hidden = false;
  $("paste-copy").hidden = false;
  $("paste-copy").onclick = () => copy(askText({ value: parts.some((p) => p.kind === "value") && !prices.length }), pasteSay);
  if (!count) { pasteSay(`자를 말을 찾지 못했습니다. ${money}`); return; }
  $("paste-all").hidden = false;
  pasteSay(`자를 말 ${count}개를 찾았습니다. ${money}`);
  pasteStage = new Stage(scene, {
    onCut: (word, left) => { if (left) pasteSay(`${left}개 남았습니다. ${money}`); },
    onDone: () => { $("paste-all").hidden = true; pasteSay(`${count}개를 잘랐습니다. ${money}`); },
  });
  $("paste-out").scrollIntoView({ block: "nearest" });
}

// 연결 -------------------------------------------------------------------

$("region").addEventListener("change", (event) => changeRegion(event.target.value));
$("find-open").addEventListener("click", () => openFind($("find-box").hidden));
$("find").addEventListener("input", drawFound);
$("find").addEventListener("keydown", (event) => {
  if (event.key === "Escape") { openFind(false); $("find-open").focus(); }
  // 한글을 조합하는 중의 엔터는 글자를 확정하는 것이라 고르지 않는다.
  if (event.key !== "Enter" || event.isComposing) return;
  event.preventDefault();
  $("found").querySelector("button")?.click();
});
document.addEventListener("click", (event) => {
  const { target } = event;
  if (target.closest(".pick")) pick(JSON.parse(target.closest(".pick").dataset.shop));
  if (target.id === "all") stage?.cutAll();
  if (target.id === "copy") copy(askNow(), say).then(() => noteShop(current.shop));
  if (target.id === "more") { expanded = true; showStores(); }
});
document.addEventListener("input", (event) => {
  if (event.target.id === "budget") { budget = Number(event.target.value); expanded = false; showStores(); }
});
document.addEventListener("change", (event) => {
  if (event.target.id !== "heard") return;
  const price = readPrice(event.target.value);
  if (!price) { say("값을 숫자로 적어 주세요. 예를 들면 18,000입니다."); return; }
  event.target.value = price.toLocaleString("ko-KR");
  say(noteShop(current.shop, price) ? `${won(price)}으로 적어 두었습니다. 다시 열면 맨 위에 보입니다.` : "이 브라우저에서는 저장할 수 없습니다.");
});
$("now").addEventListener("input", yearly);
$("ask-copy").addEventListener("click", () => copy($("ask-text").textContent, (text) => { $("picked-said").textContent = text; }));
$("keep").addEventListener("click", () => {
  const price = picked.menu && !picked.menu.quoted ? picked.menu.price : undefined;
  $("picked-said").textContent = noteShop(picked, price) ? "적어 두었습니다. 들은 값은 아래 “내 머리 적어 두기”에서 고칩니다." : "이 브라우저에서는 저장할 수 없습니다.";
});
$("paste-go").addEventListener("click", cutPaste);
$("paste-all").addEventListener("click", () => pasteStage?.cutAll());

const bookSay = (text) => { $("book-said").textContent = text; };
const weeks = () => Math.min(52, Math.max(1, Math.round(Number($("weeks").value)) || 5));
$("book-save").addEventListener("click", () => {
  const cut = $("cut-day").value;
  if (!cut || !grown(cut, new Date())) { bookSay("자른 날을 오늘이나 그 전으로 골라 주세요."); return; }
  const saved = saveBook({ cut, weeks: weeks() });
  drawReturn();
  bookSay(saved ? `적어 두었습니다. 다음 예약일은 ${shortDay(nextVisit(cut, weeks()))}입니다.` : "이 브라우저에서는 저장할 수 없습니다.");
});
$("calendar").addEventListener("click", () => {
  const day = $("cut-day").value ? nextVisit($("cut-day").value, weeks()) : addDays(new Date(), weeks() * 7);
  const text = calendar({ day: isoDay(day), title: "머리 자르는 날", place: book.shops[0] ? `${book.shops[0].where} ${book.shops[0].name}` : "", stamp: new Date() });
  const url = URL.createObjectURL(new Blob([text], { type: "text/calendar" }));
  Object.assign(document.createElement("a"), { href: url, download: "next-haircut.ics" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  bookSay(`${shortDay(day)} 예약일을 캘린더 파일로 만들었습니다.`);
});
addEventListener("popstate", () => {
  const slug = location.pathname.slice(ROOT.pathname.length).split("/")[0] || first;
  if (slug !== $("result").dataset.slug) changeRegion(slug, { push: false });
});

const first = $("result").dataset.slug;
const shownWeek = $("result").dataset.week;
const newWeek = book.week && shownWeek > book.week ? shownWeek : "";
$("cut-day").max = isoDay(new Date());
$("cut-day").value = book.cut || isoDay(new Date());
$("weeks").value = book.weeks;
$("region").value = first; // 뒤로 가기로 돌아오면 브라우저가 예전 선택을 되살린다.
drawBook();
drawReturn(newWeek);
const known = (slug) => places.some((p) => p.slug === slug);
const asked = new URLSearchParams(location.search).get("r");
const wanted = HOME ? (known(asked) ? asked : known(book.region) ? book.region : "") : "";
const newcomer = !book.seen;
saveBook({ week: shownWeek || book.week });
document.fonts.load('600 26px Hahmlet', "커트 값").catch(() => {}).then(() => document.fonts.ready).then(() => {
  if (wanted && wanted !== first) { start(); changeRegion(wanted, { push: false }); } else start({ demo: newcomer });
});
