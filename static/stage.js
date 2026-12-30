// 문장에서 머리카락을 기르고, 가위가 지나간 말과 가닥을 바닥에 떨어뜨린다.
// 글과 단추는 HTML 에 그대로 있고, 이 그림은 뒤에 깔리는 꾸밈이라 없어도 말을 자를 수 있다.
import { crossing } from "./lib.js?v=2cf5eb743c";

const still = matchMedia("(prefers-reduced-motion: reduce)");
const HAIR = ["#2a1d15", "#3a2a20", "#4b382b"];
const random = (a, b) => a + Math.random() * (b - a);

const SCISSORS = `<svg viewBox="0 0 120 70" aria-hidden="true">
<g class="blade up"><path d="M118 33 52 27 44 35 52 39z"/><path class="arm" d="M50 34 30 47"/><circle cx="20" cy="54" r="11"/></g>
<g class="blade down"><path d="M118 35 52 41 44 33 52 29z"/><path class="arm" d="M50 34 30 21"/><circle cx="20" cy="14" r="11"/><path class="arm" d="M10 9 2 4"/></g>
<circle class="pin" cx="50" cy="34" r="3.2"/></svg>`;

export class Stage {
  constructor(scene, { onCut, onDone }) {
    Object.assign(this, { scene, onCut, onDone, words: [], falling: [], landed: [], heap: [], done: false });
    this.canvas = document.createElement("canvas");
    this.canvas.setAttribute("aria-hidden", "true");
    this.tool = Object.assign(document.createElement("div"), { className: "scissors", innerHTML: SCISSORS, hidden: true });
    scene.append(this.canvas, this.tool);
    this.pen = this.canvas.getContext("2d");
    this.tick = this.tick.bind(this);
    this.listen();
    this.sizer = new ResizeObserver(() => { if (scene.clientWidth && (scene.clientWidth !== this.width || scene.clientHeight !== this.height)) this.measure(); });
    this.sizer.observe(scene);
    this.measure();
  }

  get buttons() { return [...this.scene.querySelectorAll(".w:not(.gone)")]; }

  close() {
    cancelAnimationFrame(this.frame);
    this.frame = 0;
    this.sizer.disconnect();
    this.stopped = true;
    this.abort.abort();
    this.canvas.remove();
    this.tool.remove();
  }

  measure() {
    const { scene, canvas } = this;
    const before = this.width;
    this.width = scene.clientWidth;
    this.height = scene.clientHeight;
    if (!this.width) return;
    const ratio = Math.min(2, devicePixelRatio || 1);
    canvas.width = this.width * ratio;
    canvas.height = this.height * ratio;
    this.pen.setTransform(ratio, 0, 0, ratio, 0, 0);
    this.floor = this.height - 6;
    for (const bit of this.landed) {
      if (before) bit.x *= this.width / before;
      bit.y += this.floor - (this.oldFloor ?? this.floor);
    }
    if (before !== this.width) this.heap = new Array(Math.ceil(this.width / 8) + 1).fill(0);
    this.oldFloor = this.floor;
    this.words = this.buttons.map((button) => this.grow(button));
    this.lines = this.readLines();
    this.draw(0);
  }

  // 글자가 놓인 자리를 줄마다 모은다. 윗줄의 가닥은 이 자리에서 옅어져 글을 가리지 않는다.
  readLines() {
    const home = this.scene.getBoundingClientRect(), talk = this.scene.querySelector(".talk p");
    const half = parseFloat(getComputedStyle(talk).fontSize) * 0.68, lines = [];
    const walker = document.createTreeWalker(talk, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode, button = node.parentElement.closest(".w"), range = document.createRange();
      if (button?.classList.contains("gone")) continue;
      range.selectNodeContents(node);
      for (const r of range.getClientRects()) {
        if (r.width < 3) continue;
        const middle = r.top + r.height / 2 - home.top;
        let line = lines.find((l) => Math.abs(l.middle - middle) < half);
        if (!line) lines.push(line = { middle, top: middle - half, bottom: middle + half, spots: [] });
        line.spots.push({ x: r.left - home.left - 3, w: r.width + 6, button });
      }
    }
    return lines.sort((a, b) => a.middle - b.middle);
  }

  // 글자 획의 맨 아래 먹을 찾아 거기서 가닥을 기른다.
  grow(button) {
    const home = this.scene.getBoundingClientRect(), box = button.getBoundingClientRect();
    const rect = { x: box.left - home.left, y: box.top - home.top, w: box.width, h: box.height };
    const style = getComputedStyle(button), text = button.textContent;
    const font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    const paper = document.createElement("canvas");
    paper.width = Math.ceil(rect.w);
    paper.height = Math.ceil(rect.h);
    const pen = paper.getContext("2d", { willReadFrequently: true });
    pen.font = font;
    const m = pen.measureText(text);
    const base = (rect.h - (m.fontBoundingBoxAscent + m.fontBoundingBoxDescent)) / 2 + m.fontBoundingBoxAscent;
    pen.fillText(text, 0, base);
    const ink = paper.width && paper.height ? pen.getImageData(0, 0, paper.width, paper.height).data : [];
    const long = this.scene.classList.contains("long");
    const strands = [];
    for (let x = 1; x < paper.width; x += long ? 3 : 2) {
      let y = paper.height - 1;
      while (y > 0 && ink[(y * paper.width + Math.floor(x)) * 4 + 3] < 110) y--;
      // 획이 글자 중간에서 끝나는 자리는 비운다. 거기서 기르면 가닥이 제 글자를 가린다.
      if (y < base - parseFloat(style.fontSize) * 0.16) continue;
      const top = rect.y + y, room = Math.max(24, this.floor - 14 - top);
      const reach = Math.min(room, long ? 90 : 300) * random(0.5, 1);
      strands.push({ x: rect.x + x, top, bottom: top + reach, bend: random(-9, 9), wave: random(0, 6),
        width: random(0.7, 1.5), color: HAIR[Math.floor(random(0, 3))] });
    }
    return { button, rect, text, font, base, strands };
  }

  line(strand, sway = 0) {
    const { pen } = this;
    const long = strand.bottom - strand.top, tip = strand.x + strand.bend + sway * (long / 120);
    pen.strokeStyle = strand.color;
    pen.lineWidth = strand.width;
    pen.beginPath();
    pen.moveTo(strand.x, strand.top);
    pen.bezierCurveTo(strand.x, strand.top + long * 0.35, tip - strand.bend * 1.6, strand.top + long * 0.7, tip, strand.bottom);
    pen.stroke();
  }

  bit(b) {
    const { pen } = this;
    pen.save();
    pen.translate(b.x, b.y);
    pen.rotate(b.turn);
    if (b.text) {
      pen.font = b.font;
      pen.strokeStyle = "#e4eae2";
      pen.lineWidth = 5;
      pen.strokeText(b.text, -b.w / 2, b.h / 3);
      pen.fillStyle = "#1f1813";
      pen.fillText(b.text, -b.w / 2, b.h / 3);
    } else {
      pen.strokeStyle = b.color;
      pen.lineWidth = b.width;
      pen.beginPath();
      pen.moveTo(-b.w / 2, 0);
      pen.quadraticCurveTo(0, b.arc, b.w / 2, 0);
      pen.stroke();
    }
    pen.restore();
  }

  draw(now) {
    this.pen.clearRect(0, 0, this.width, this.height);
    const { pen } = this;
    pen.lineJoin = "round";
    const sway = (s) => (still.matches || !now ? 0 : Math.sin(now / 520 + s.wave) * 3.4 + (this.wind ?? 0));
    const waiting = new Set(this.words);
    for (const line of this.lines) {
      // 위에서 내려온 가닥을 이 줄의 글자 자리에서만 옅게 지운 뒤, 이 줄의 가닥을 그린다.
      const veil = pen.createLinearGradient(0, line.top, 0, line.bottom);
      for (const [at, alpha] of [[0, 0], [0.16, 0.9], [0.84, 0.9], [1, 0]]) veil.addColorStop(at, `rgba(0, 0, 0, ${alpha})`);
      pen.globalCompositeOperation = "destination-out";
      pen.fillStyle = veil;
      for (const spot of line.spots) {
        if (!spot.button?.classList.contains("gone")) pen.fillRect(spot.x, line.top, spot.w, line.bottom - line.top);
      }
      pen.globalCompositeOperation = "source-over";
      for (const word of waiting) {
        if (word.rect.y > line.middle) continue;
        for (const s of word.strands) this.line(s, sway(s));
        waiting.delete(word);
      }
    }
    for (const b of this.landed) if (!b.text) this.bit(b);
    for (const b of this.landed) if (b.text) this.bit(b);
    for (const b of this.falling) this.bit(b);
  }

  // 떨어진 것이 쌓인 높이. 가닥은 낮게, 말은 글자 두께만큼 쌓인다.
  rest(b) {
    const half = Math.max(4, b.w / 2);
    b.x = Math.max(half + 4, Math.min(this.width - half - 4, b.x));
    const from = Math.max(0, Math.floor((b.x - half) / 8)), to = Math.min(this.heap.length - 1, Math.floor((b.x + half) / 8));
    let high = 0;
    for (let i = from; i <= to; i++) high = Math.max(high, this.heap[i]);
    return { from, to, y: this.floor - Math.min(high, 88) - (b.text ? b.h / 3 : 1) };
  }

  settle(b) {
    const { from, to, y } = this.rest(b);
    b.y = y;
    b.turn = b.text ? Math.max(-0.16, Math.min(0.16, b.turn)) : b.turn;
    for (let i = from; i <= to; i++) this.heap[i] += b.text ? b.h * 0.62 : 0.22;
    this.landed.push(b);
  }

  drop(word, at) {
    const bits = [];
    for (const s of word.strands) {
      const cut = at == null ? random(s.top, s.bottom) : Math.min(s.bottom, Math.max(s.top, at + random(-3, 3)));
      for (const [a, b] of [[s.top, cut], [cut, s.bottom]]) {
        if (b - a < 6) continue;
        const size = Math.min(b - a, random(26, 64));
        bits.push({ x: s.x + random(-4, 4), y: (a + b) / 2, w: size, arc: random(-14, 14), turn: Math.PI / 2, color: s.color, width: s.width,
          vx: random(-26, 26), vy: random(-10, 40), spin: random(-3.4, 3.4), lie: random(-0.5, 0.5) });
      }
    }
    const { rect } = word;
    const letters = { text: word.text, font: word.font, x: rect.x + rect.w / 2, y: rect.y + rect.h / 2, w: rect.w, h: Math.min(rect.h, 40), turn: 0,
      vx: random(-16, 16), vy: -50, spin: random(-0.5, 0.5), lie: random(-0.14, 0.14) };
    if (still.matches) {
      for (const b of [...bits, letters]) { b.turn = b.lie; this.settle(b); }
      this.draw(0);
    } else {
      this.falling.push(...bits, letters);
      this.wake(2600);
    }
  }

  wake(ms) {
    if (still.matches || this.stopped) return;
    this.until = Math.max(this.until ?? 0, performance.now() + ms);
    if (!this.frame) { this.last = performance.now(); this.frame = requestAnimationFrame(this.tick); }
  }

  tick(now) {
    const dt = Math.min(0.034, (now - this.last) / 1000);
    this.last = now;
    this.wind = (this.wind ?? 0) * 0.93;
    const flying = [];
    for (const b of this.falling) {
      b.vy += 1250 * dt;
      b.vx *= 0.985;
      b.x += b.vx * dt;
      b.y += b.vy * dt;
      b.turn += b.spin * dt;
      if (b.y >= this.rest(b).y) { b.turn = b.lie; this.settle(b); } else flying.push(b);
    }
    this.falling = flying;
    this.draw(now);
    this.frame = flying.length || now < this.until ? requestAnimationFrame(this.tick) : 0;
  }

  cut(button, at) {
    const index = this.words.findIndex((w) => w.button === button);
    if (index < 0 || button.classList.contains("gone")) return;
    const hadFocus = document.activeElement === button;
    const [word] = this.words.splice(index, 1);
    button.classList.add("gone");
    button.disabled = true;
    this.drop(word, at);
    if (this.touching) navigator.vibrate?.(12);
    const left = this.buttons;
    if (hadFocus && left.length) left[0].focus({ preventScroll: true });
    this.onCut(word.text, left.length);
    if (!left.length) this.finish(hadFocus);
  }

  cutAll() {
    this.stopDemo?.();
    this.buttons.forEach((button, i) => (still.matches ? this.cut(button) : setTimeout(() => this.cut(button), i * 110)));
  }

  finish(hadFocus) {
    if (this.done) return;
    this.done = true;
    // 자른 말이 떨어지는 것을 본 뒤에 남은 말을 붙인다.
    setTimeout(() => {
      if (this.stopped) return;
      this.scene.classList.add("trimmed");
      this.measure();
      this.onDone(hadFocus);
    }, still.matches ? 0 : 650);
  }

  // 가위가 from 에서 to 로 지나갔다.
  swipe(from, to) {
    this.wind = Math.max(-26, Math.min(26, (this.wind ?? 0) + (to.x - from.x) * 0.5));
    for (const word of [...this.words]) {
      const { x, y, w, h } = word.rect;
      const steps = Math.ceil(Math.hypot(to.x - from.x, to.y - from.y) / 6) + 1;
      let hit = null;
      for (let i = 0; i <= steps && hit === null; i++) {
        const px = from.x + (to.x - from.x) * (i / steps), py = from.y + (to.y - from.y) * (i / steps);
        if (px >= x && px <= x + w && py >= y + 6 && py <= y + h - 6) hit = py;
      }
      if (hit === null) {
        const cuts = word.strands.map((s) => crossing(from, to, s)).filter((v) => v !== null);
        word.snips = (word.snips ?? 0) + cuts.length;
        if (word.snips >= Math.min(4, word.strands.length)) hit = cuts.at(-1);
      }
      if (hit !== null && hit !== undefined) this.cut(word.button, hit);
    }
  }

  point(event) {
    const box = this.scene.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top };
  }

  hold(p, snip) {
    this.tool.hidden = false;
    this.tool.style.transform = `translate(${p.x}px, ${p.y}px)`;
    this.tool.classList.toggle("snip", snip);
  }

  listen() {
    this.abort = new AbortController();
    const on = (target, name, fn) => target.addEventListener(name, fn, { signal: this.abort.signal });
    let last = null, moved = false;
    on(this.scene, "pointerdown", (event) => {
      if (event.button || this.done || event.target.closest("a")) return;
      this.stopDemo?.();
      this.touching = event.pointerType === "touch";
      last = this.point(event);
      moved = false;
    });
    on(window, "pointermove", (event) => {
      if (!last) return;
      const p = this.point(event), far = Math.hypot(p.x - last.x, p.y - last.y);
      if (far < 4) return;
      moved = true;
      this.hold(p, Math.floor((p.x + p.y) / 22) % 2 === 0);
      this.swipe(last, p);
      this.wake(900);
      last = p;
    });
    const end = () => { if (last) { last = null; this.tool.hidden = true; } };
    on(window, "pointerup", end);
    on(window, "pointercancel", end);
    on(this.scene, "click", (event) => {
      const button = event.target.closest(".w");
      if (!button) return;
      this.stopDemo?.();
      if (!moved || event.detail === 0) this.cut(button);
    });
    on(this.scene, "dragstart", (event) => event.preventDefault());
  }

  // 처음 온 사람에게 가위가 첫 말을 한 번 지나가 보인다.
  demo() {
    const word = this.words[0];
    if (!word || still.matches || this.words.length < 2) return;
    const { x, y, w, h } = word.rect, start = performance.now(), line = Math.min(this.floor - 30, y + h + 14);
    const from = Math.max(-30, x - 70), to = Math.min(this.width + 10, x + w + 40);
    let live = true;
    this.stopDemo = () => { live = false; this.tool.hidden = true; this.stopDemo = null; };
    const step = (now) => {
      if (!live || this.stopped) return;
      const t = Math.min(1, (now - start) / 1500), p = { x: from + (to - from) * t, y: line + Math.sin(t * 9) * 2 };
      this.hold(p, Math.floor(now / 130) % 2 === 0);
      const crossed = p.x > x + w * 0.6;
      if (crossed && this.words[0] === word) this.cut(word.button, p.y);
      if (t < 1) requestAnimationFrame(step); else this.stopDemo?.();
    };
    this.wake(2600);
    requestAnimationFrame(step);
  }
}
