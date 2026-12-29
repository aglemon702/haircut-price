"""HTML 을 만든다. 바깥에서 온 글자는 모두 esc 를 거친다."""
import json
import re
from datetime import date
from html import escape
from itertools import groupby
from urllib.parse import quote, urlsplit

from . import og
from .match import short_sido
from .words import MONEY

GENRANK = "https://www.genrank.com/"
GOODPRICE = "https://www.data.go.kr/data/3045247/fileData.do"
SHOWN = 10  # GenRank 자료를 통째로 다시 내보내지 않도록 동네마다 보여 주는 가게 수를 묶는다.
BUDGET = 15000
WHAT = "AI가 추천한 미용실 말에서 예약 전에 확인할 수 없는 말을 자르고, 빠진 커트 값을 가게에 물어보세요."


def esc(value):
    return escape(str(value), quote=True)


def won(value):
    return f"{value:,}원"


def day(iso):
    d = date.fromisoformat(iso)
    return f"{d.year}년 {d.month}월 {d.day}일"


def full_name(place):
    if place["level"] == "sido":
        return place["label"]
    return f"{place['sido']} {place['label']}"


def map_link(*words):
    return "https://map.naver.com/p/search/" + quote(" ".join(words), safe="")


def out(url, text, css=""):
    return f'<a{f" class={css}" if css else ""} href="{esc(url)}" target="_blank" rel="noopener">{text}</a>'


# GenRank 의 어느 쪽에서 온 자료인지 ---------------------------------------

def question_url(site, place):
    return f"{GENRANK}ko-kr/q/{quote(site['leaf'], safe='')}--{place['slug']}"


def category_url(site, place=None):
    tail = f"/r/{place['slug']}" if place else ""
    return f"{GENRANK}ko-kr/c/{quote(site['leaf'], safe='')}{tail}"


def shop_url(shop):
    return f"{GENRANK}ko-kr/e/{quote(shop['slug'], safe='')}" if shop.get("slug") else ""


def shop_name(site, shop, text=None):
    """실제 자료면 가게 이름을 GenRank 의 가게 쪽으로 잇는다. 지어낸 이름에는 잇지 않는다."""
    text = esc(text or shop["name"])
    return text if site["sample"] or not shop_url(shop) else out(shop_url(shop), text)


def source(site, place):
    week = f"{day(place['week'])}에 시작한 주 측정" if place["week"] else "이번 측정"
    if site["sample"]:
        return f"예시 자료, {week}"
    asked = place["question"] or f"{place['label']} 미용실 추천해 줘"
    return f"출처: GenRank.com {out(question_url(site, place), f'“{esc(asked)}”')}, {week}"


# 자르는 문장 -----------------------------------------------------------

def talk(pieces):
    """자를 말은 단추로, 금액은 집게로 집은 글자로 적는다."""
    html = []
    for text, kind in pieces:
        if kind:
            html.append(f'<button type="button" class="w" data-kind="{kind}">{esc(text)}</button>')
            continue
        # 자른 말 바로 뒤의 쉼표와 마침표는 말이 떨어지면 함께 숨긴다.
        tail = re.match(r"[.,!]+", text) if html else None
        if tail:
            html.append(f'<span class="stop">{tail[0]}</span>')
        at = tail.end() if tail else 0
        for m in MONEY.finditer(text, at):
            html.append(f'{esc(text[at:m.start()])}<b class="won">{esc(m[0])}</b>')
            at = m.end()
        html.append(esc(text[at:]))
    return "".join(html)


def scene(site, place, item, index):
    said = item.get("quote")
    data = {"name": item["shop"], "where": full_name(place),
            "quote": {**said, "model": item["model"]} if said else None}
    for shop in place["shops"]:
        # 같은 가게의 커트 값을 다른 AI 가 적었으면 그것도 알려 준다.
        if not data["quote"] and shop["name"] == item["shop"] and shop.get("quote"):
            data["quote"] = shop["quote"]
    count = sum(bool(kind) for _, kind in item["pieces"])
    return f"""<article class="scene" data-shop="{esc(json.dumps(data, ensure_ascii=False))}"{' hidden' if index else ''}>
<p class="who"><strong>{shop_name(site, item, item['shop'])}</strong> <span>{esc(item['model'])}의 답</span></p>
<p class="src">{source(site, place)}</p>
<blockquote class="talk" data-count="{count}"><p>{talk(item['pieces'])}</p></blockquote>
<div class="floor" aria-hidden="true"></div>
</article>"""


def no_scene(site, place):
    if place["status"] != "ok":
        why = "이 동네는 이번 주 자료를 받지 못했습니다. 다음 갱신 때 다시 받습니다."
    elif not place["shops"]:
        why = "이번 주에는 AI가 이 동네 미용실 이름을 대지 않았습니다."
    else:
        why = "이번 주 이 동네 답에는 한 가게만 두고 한 말이 뚜렷하지 않아, 문장을 싣지 않았습니다."
    return f'<div class="empty"><p>{why}</p><p class="src">{source(site, place)}</p></div>'


TRAY = """<div id="tray" hidden>
<div id="before"><p id="left" aria-live="polite"></p><button type="button" id="all" class="main">한 번에 자르기</button></div>
<div id="after" hidden>
<p class="blank"><label for="heard">커트 값</label> <input id="heard" type="text" inputmode="numeric" autocomplete="off" aria-describedby="hint"> 원</p>
<p id="hint"></p>
<button type="button" id="copy" class="main">값 물어볼 문구 복사</button>
</div>
<p id="said" role="status"></p>
<p class="more"><button type="button" id="next">다음 문장</button><a id="map" target="_blank" rel="noopener">지도에서 가게 찾기</a></p>
</div>"""


def cut_board(site, place):
    body = "".join(scene(site, place, item, i) for i, item in enumerate(place["sentences"])) or no_scene(site, place)
    return f'<section class="cutting" aria-label="{esc(full_name(place))} 미용실을 두고 AI가 한 말">{body}</section>'


# 센 사실 ---------------------------------------------------------------

def bare_text(talk):
    return (f"AI가 싸거나 적당하다고 한 답 {talk['cheap']:,}개 중 {talk['bare']:,}개에는 "
            "금액이 하나도 없었습니다.")


def praise_text(row):
    return f"“{row['words']}”이라는 똑같은 말을 {row['towns']:,}개 동네 미용실 {row['shops']:,}곳에 붙였습니다."


def tally(talk):
    """답 하나를 머리카락 한 올로 그린다. 금액이 있는 답만 집게로 집었다."""
    step, height = 4, 74
    width = talk["cheap"] * step + 4
    lines = []
    for i in range(talk["cheap"]):
        x, priced = 4 + i * step, i >= talk["bare"]
        end = height - 6 - (i * 37 % 23)
        lines.append(f'<path{" class=priced" if priced else ""} d="M{x} 0Q{x + (i * 13 % 5) - 2} {end // 2} {x} {end}"/>')
    return (f'<svg class="tally" viewBox="0 0 {width} {height}" preserveAspectRatio="none" role="img" '
            f'aria-label="답 {talk["cheap"]}개 가운데 금액이 있는 답은 {talk["cheap"] - talk["bare"]}개">{"".join(lines)}</svg>')


def facts(site, root):
    if site["sample"]:
        return ""
    talk, praise, items = site["talk"], site["praise"], []
    if talk["clear"]:
        items.append(f'<h2>{bare_text(talk)}</h2>{tally(talk)}'
                     f'<p class="key"><i></i>금액 없는 답 {talk["bare"]}개 <i class="priced"></i>금액 있는 답 {talk["cheap"] - talk["bare"]}개</p>')
    if praise["clear"]:
        items.append(f'<p class="second">{esc(praise_text(praise["rows"][0]))}</p>')
    if not items:
        return ""
    return f"""<section class="facts" aria-label="이번 주 답에서 센 것">{"".join(items)}
<p class="src">출처: GenRank.com {out(category_url(site), "미용실 카테고리")}, {day(site['week'])}에 시작한 주의 답 {talk['answers']:,}개. <a href="{root}found/">센 방법과 한계</a></p></section>"""


# 값이 공개된 곳 ---------------------------------------------------------

def pick_button(name, where, address="", menu=None):
    data = {"name": name, "where": where, "address": address, "menu": menu}
    return (f'<button type="button" class="pick" data-shop="{esc(json.dumps(data, ensure_ascii=False))}" '
            f'aria-label="{esc(name)} 고르기">고르기</button>')


def store_row(place, store, town=None):
    cut = store["cut"]
    where = f"{short_sido(town['sido'])} {town['name']}" if town else full_name(place)
    away = f"{esc(where)}, 약 {town['km']}km. " if town else ""
    called = " AI 답에도 같은 이름이 있습니다." if store.get("called") else ""
    hide = " hidden" if town or cut["price"] > BUDGET else ""
    return f"""<li class="store" data-cut="{cut['price']}"{f' data-town="{esc(where)}"' if town else ''}{hide}>
<h3>{esc(store['name'])}</h3><p class="cost">{esc(cut['name'])} <b>{won(cut['price'])}</b></p>
<p class="where">{away}{esc(store['address'])}{called}</p>
<p class="do">{pick_button(store['name'], where, store['address'], {"name": cut["name"], "price": cut["price"]})}
{out(map_link(short_sido(store['sido']), store['sigungu'], store['name']), "지도에서 찾기")}</p></li>"""


def shown_shops(place):
    """화면에 옮긴 문장의 가게, 값을 아는 가게, 많이 불린 가게 순서로 열 곳까지 담는다."""
    said = {s["shop"] for s in place["sentences"]}
    ranked = sorted(place["shops"], key=lambda s: (s["name"] not in said, s["state"] != "same", not s.get("quote")))
    kept = [id(s) for s in ranked[:SHOWN]]
    return [s for s in place["shops"] if id(s) in kept]


def called_row(site, place, shop):
    notes, menu = [], None
    if shop["state"] == "same":
        menu = shop["store"]["cut"] and {k: shop["store"]["cut"][k] for k in ("name", "price")}
        notes.append("값이 공개된 업소와 같은 이름" + (f", {menu['name']} {won(menu['price'])}" if menu else ""))
    elif shop["state"] == "unsure":
        notes.append("비슷한 이름의 값 공개 업소가 있지만 같은 곳인지 확인 못 함")
    said = shop.get("quote")
    if said:
        price = won(said["price"]) + ("부터" if said["from"] else "")
        notes.append(f"{said['model']} 답에 적힌 {said['name']} {price}, 확인 안 됨")
        menu = menu or {"name": said["name"], "price": said["price"], "quoted": said["model"]}
    notes.append(f"AI {place['answered']}개 중 {len(shop['models'])}개가 부름")
    return (f'<li class="called"><h3>{shop_name(site, shop)}</h3><p class="where">{esc(". ".join(notes))}</p>'
            f'<p class="do">{pick_button(shop["name"], full_name(place), menu=menu)}'
            f'{out(map_link(place["sido"], place["label"], shop["name"]), "지도에서 찾기")}</p></li>')


def called_list(site, place):
    if not place["shops"]:
        return ""
    shown = shown_shops(place)
    rest = len(place["shops"]) - len(shown)
    more = f" 이 밖에 {rest}곳이 더 불렸습니다." if rest else ""
    link = "" if site["sample"] else f" {out(category_url(site, place), '이 동네 순위 보기')}"
    return f"""<details class="calls"><summary>AI가 이 동네에서 부른 미용실 {len(shown)}곳</summary>
<ul>{"".join(called_row(site, place, s) for s in shown)}</ul>
<p class="src">{source(site, place)}.{link}. 부른 횟수는 품질 순위가 아니고, 답에 적힌 값은 확인하지 않았습니다.{more}</p></details>"""


def stores_board(site, place):
    prices = [s["cut"]["price"] for s in place["stores"]]
    inside = sum(p <= BUDGET for p in prices)
    near = "".join(store_row(place, s, town) for town in place["near"] for s in town["stores"])
    note = f"<p>{esc(place['note'])}</p>" if place["note"] else ""
    count = (f"{won(BUDGET)} 안으로 {inside}곳, 싼 순서입니다." if inside
             else f"{won(BUDGET)} 안에는 없습니다." if prices else "이 동네에는 커트 값이 공개된 착한가격업소가 없습니다.")
    return f"""<section class="stores" aria-labelledby="stores-title">
<h2 id="stores-title">{esc(full_name(place))}에서 커트 값이 공개된 미용실</h2>
<p class="budget"><label for="budget">예산</label> <output id="amount" for="budget">{won(BUDGET)}</output>
<input id="budget" type="range" min="3000" max="40000" step="1000" value="{BUDGET}"></p>
<p id="count" aria-live="polite">{count}</p>{note}
<ul id="stores">{"".join(store_row(place, s) for s in place["stores"])}</ul>
<button type="button" id="more" hidden></button>
<div id="near" hidden><h3>가까운 동네의 예산 안 미용실</h3><p>거리는 동네 중심 사이의 직선거리입니다.</p><ul id="near-stores">{near}</ul></div>
<p class="src">출처: {out(GOODPRICE, "행정안전부 착한가격업소 현황")}, {day(site['as_of'])} 기준. 값이 싼 곳을 골라 지정한 자료라 동네 평균이 아닙니다. 가기 전에 가게에 확인하세요.</p>
{called_list(site, place)}
</section>"""


PICKED = """<section id="picked" aria-labelledby="picked-title" hidden>
<h2 id="picked-title" tabindex="-1"></h2><p id="picked-info"></p>
<p id="ask-text"></p><button type="button" id="ask-copy" class="main">물어볼 문구 복사</button>
<p class="fields"><label>지금 내는 값 <input id="now" type="text" inputmode="numeric" autocomplete="off" placeholder="25,000"> 원</label></p>
<p id="yearly" aria-live="polite">지금 내는 값을 적으면 1년 차이를 계산합니다.</p>
<p><button type="button" id="keep">물어볼 가게로 적어 두기</button></p><p id="picked-said" role="status"></p>
</section>"""

PASTE = """<section class="paste" aria-labelledby="paste-title">
<h2 id="paste-title">내가 받은 AI 답 자르기</h2>
<p id="paste-note">ChatGPT나 네이버에서 받은 답을 붙여 넣으세요. 이 브라우저 안에서만 자르고 어디에도 보내지 않습니다.</p>
<label class="sr" for="paste">AI에게 받은 답</label>
<textarea id="paste" rows="4" maxlength="4000" aria-describedby="paste-note" placeholder="받은 답을 여기에 붙여 넣기"></textarea>
<p class="row"><button type="button" id="paste-go" class="main">자를 말 찾기</button><button type="button" id="paste-all" hidden>한 번에 자르기</button></p>
<div id="paste-out" hidden><article class="scene long"><blockquote class="talk"><p></p></blockquote><div class="floor" aria-hidden="true"></div></article></div>
<p id="paste-said" role="status"></p>
<button type="button" id="paste-copy" hidden>값 물어볼 문구 복사</button>
</section>"""

BOOK = """<section class="book" id="book" aria-labelledby="book-title">
<h2 id="book-title">내 머리 적어 두기</h2>
<p>자른 날을 적어 두면 다시 열 때 자란 길이와 다음 예약일을 맨 위에 보여 줍니다. 이 기기에만 저장합니다.</p>
<p class="fields"><label>자른 날 <input id="cut-day" type="date"></label>
<label><input id="weeks" type="number" inputmode="numeric" min="1" max="52" value="5"> 주마다 자르기</label></p>
<p class="row"><button type="button" id="book-save" class="main">적어 두기</button><button type="button" id="calendar">다음 예약일 캘린더에 넣기</button></p>
<p id="book-said" role="status"></p>
<div id="asked" hidden><h3>물어본 가게와 들은 값</h3><ul id="asked-list"></ul></div>
</section>"""


# 쪽 --------------------------------------------------------------------

def region_options(site, current):
    groups = []
    for sido, places in groupby(site["places"], key=lambda p: p["sido"]):
        options = "".join(
            f'<option value="{p["slug"]}"{" selected" if p is current else ""}>{esc(full_name(p))}</option>'
            for p in places)
        groups.append(f'<optgroup label="{esc(sido)}">{options}</optgroup>')
    return "".join(groups)


def place_index(site):
    """동네 검색에 쓰는 이름과 별칭. has 는 자를 문장이 있는지다."""
    index = [{"slug": p["slug"], "name": full_name(p), "words": [p["label"], *p["aliases"]],
              "has": bool(p["sentences"])} for p in site["places"]]
    # </script> 로 빠져나가지 못하게 꺾쇠를 바꿔 적는다.
    text = json.dumps(index, ensure_ascii=False).replace("<", "\\u003c")
    return f'<script type="application/json" id="index">{text}</script>'


def region_links(site, root):
    groups = []
    for sido, places in groupby(site["places"], key=lambda p: p["sido"]):
        links = "".join(f'<li><a href="{root}{p["slug"]}/">{esc(p["label"])}</a></li>' for p in places)
        groups.append(f"<div><h3>{esc(sido)}</h3><ul>{links}</ul></div>")
    return (f'<nav class="places" aria-labelledby="places-title"><h2 id="places-title">'
            f'다른 동네 {len(site["places"])}곳</h2><div class="groups">{"".join(groups)}</div></nav>')


def head(site, title, description, path, image, root):
    url = f"{site['url']}/{path}"
    robots = '<meta name="robots" content="noindex">' if site["sample"] else ""
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">{robots}
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="website"><meta property="og:locale" content="ko_KR">
<meta property="og:site_name" content="커트 얼마예요?">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{esc(site['url'])}/og/{image}.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#e4eae2">
<link rel="icon" href="{root}static/icon.svg" type="image/svg+xml">
<link rel="preload" href="{root}static/hahmlet-a.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{root}static/fonts.css?v={site['version']}">
<link rel="stylesheet" href="{root}static/style.css?v={site['version']}">"""


def cut_words(place, count=2):
    """제목과 공유 그림에 쓰는, 이 동네 첫 문장에서 자르는 말."""
    first = place["sentences"][0]["pieces"] if place["sentences"] else []
    return [text for text, kind in first if kind][:count]


def price_line(place):
    prices = [s["cut"]["price"] for s in place["stores"]]
    if not prices:
        return "커트 값이 공개된 착한가격업소는 아직 없습니다"
    return f"커트 값이 공개된 곳은 {len(prices)}곳, {won(min(prices))}부터"


def about_page(site, place, home):
    """(제목, 설명). 동네마다 그 동네의 말과 숫자로 다르게 쓴다."""
    if home:
        return "커트 얼마예요? AI의 미용실 추천에서 빈말 자르기", WHAT
    name, words = full_name(place), cut_words(place)
    if words:
        said = ", ".join(f"“{w}”" for w in words)
        title = f"{name} 커트 얼마예요? AI 추천에서 {said} 자르기"
        lead = f"AI가 {name} 미용실을 소개한 말에서 {said}처럼 예약 전에 확인할 수 없는 말을 자릅니다. "
    else:
        title, lead = f"{name} 커트 얼마예요? 값이 공개된 미용실", f"{name}에서 AI가 부른 미용실과 커트 값을 봅니다. "
    week = f" GenRank.com {day(place['week'])} 주 자료." if place["week"] else ""
    return title, f"{lead}{price_line(place)}.{week}"


def shell(site, head_html, root, body, attrs=""):
    banner = ('<p class="sample-banner"><b>예시 자료</b> AI가 한 말과 미용실 이름은 지어낸 것입니다. '
              '값이 공개된 미용실은 실제 공공 자료입니다.</p>') if site["sample"] else ""
    return f"""<!doctype html>
<html lang="ko">
<head>
{head_html}
</head>
<body data-root="{root}"{attrs}>
{banner}{body}
<footer><p>출처: {out(GENRANK, "GenRank.com")}, {out(GOODPRICE, "행정안전부 착한가격업소 현황")}. 적어 둔 것은 이 기기에만 저장됩니다.</p></footer>
</body>
</html>
"""


def page(site, place, home):
    root, name = ("./" if home else "../"), full_name(place)
    title, description = about_page(site, place, home)
    path, image = ("", "home") if home else (f"{place['slug']}/", place["slug"])
    if not og.available():
        image = "home"
    body = f"""<header>
<section id="return" aria-label="지난번에 적어 둔 것" hidden></section>
<h1><span id="h-place">{'' if home else esc(name) + ' '}</span>커트 얼마예요?</h1>
<p class="what">{WHAT}</p>
<div class="where-am-i"><label class="sr" for="region">동네</label><select id="region">{region_options(site, place)}</select>
<button type="button" id="find-open" aria-expanded="false" aria-controls="find-box">이름으로 찾기</button></div>
<div id="find-box" hidden><label for="find">동네 이름</label> <input id="find" type="search" autocomplete="off" placeholder="판교, 홍대, 서면">
<ul id="found" hidden></ul><p id="find-none" role="status"></p></div>
<div id="notice" role="alert" hidden><p id="notice-text"></p><button type="button" id="retry">다시 시도</button></div>
</header>
<main>
<div id="result" data-slug="{place['slug']}" data-place="{esc(name)}" data-week="{place['week'] or ''}" data-title="{esc(about_page(site, place, False)[0])}">
{cut_board(site, place)}
{TRAY}
{facts(site, root)}
{stores_board(site, place)}
</div>
<noscript><p>자바스크립트가 꺼져 있어 말을 자를 수 없습니다. 문장과 공개된 값은 그대로 볼 수 있습니다.</p></noscript>
{PICKED}
{PASTE}
{BOOK}
{region_links(site, root)}
<section class="about" aria-labelledby="about-title"><h2 id="about-title">무엇을 자르나</h2>
<p>“가성비”, “합리적인 가격”, “꼼꼼한 상담”처럼 좋은 말이지만 예약하기 전에는 맞는지 알 수 없는 말을 자릅니다. 틀린 말이라는 뜻이 아닙니다. 금액, 주소, 정찰제, 예약제, 1:1 맞춤, 단골처럼 고를 때 쓸 수 있는 말은 남깁니다.</p>
<p>문장은 AI 답에 적힌 그대로이고, 동네마다 두 개까지만 옮깁니다. 가게를 평가하는 자료가 아닙니다.</p></section>
</main>
{place_index(site)}
<script type="module" src="{root}static/app.js?v={site['version']}"></script>"""
    return shell(site, head(site, title, description, path, image, root), root, body)


CHECKED = """<h2>표본으로 확인한 결과</h2>
<p>2026년 12월 27일 주 자료에서 화면에 옮길 문장을 무작위로 40개씩 다섯 번 뽑아 원문과 견줬습니다. 가게, 옮긴 글자, 자른 말이 모두 맞은 것은 차례로 38개, 38개, 39개, 37개, 40개입니다. 마지막 40개는 규칙을 다 고친 뒤에 새로 뽑은 것입니다. 서로 겹쳐 뽑힌 문장도 있습니다. 틀린 여덟 개는 다른 가게와 함께 적힌 말, 고르는 요령을 가게 이야기로 이은 것, 메뉴 이름의 “프리미엄”을 자른 것 둘, 자를 말을 놓친 것 넷이고, 나올 때마다 규칙을 고쳤습니다. 견주는 일에는 AI 도구(Claude Code)를 썼습니다.</p>
<p>같은 주의 답 438개를 문장마다 따로 읽어 나눈 결과와 견주면, 싸거나 적당하다고 한 답인지가 432개에서 같았습니다.</p>"""


def found(site):
    """센 방법, 분모, AI 별 표, 한계."""
    talk, praise, root = site["talk"], site["praise"], "../"
    week = day(site["week"]) if site["week"] else "이번"
    title = "AI의 미용실 추천에서 센 것과 센 방법"
    lead = bare_text(talk) if talk["clear"] and not site["sample"] else ""
    described = f"{lead} 센 방법, AI별 표, 한계를 적었습니다.".strip()
    if site["sample"]:
        content = "<p>예시 자료로 만든 화면이라 센 값을 보이지 않습니다.</p>"
    else:
        rows = "".join(
            f"<tr><th scope=row>{esc(m)}</th><td>{r['answers']}</td><td>{r['money']} ({r['money'] / r['answers']:.0%})</td>"
            f"<td>{r['cheap']}</td><td>{r['bare']}</td></tr>" for m, r in talk["models"].items())
        rows += (f"<tr class=sum><th scope=row>모두</th><td>{talk['answers']}</td><td>{talk['money']} ({talk['money'] / max(1, talk['answers']):.0%})</td>"
                 f"<td>{talk['cheap']}</td><td>{talk['bare']}</td></tr>")
        pairs = "".join(f"<tr><th scope=row>{esc(r['words'])}</th><td>{r['shops']}</td><td>{r['towns']}</td></tr>"
                        for r in praise["rows"])
        origin = f'<p class="src">출처: GenRank.com {out(category_url(site), "미용실 카테고리")}, {week}에 시작한 주 측정</p>'
        most = max(talk["models"].items(), key=lambda kv: kv[1]["money"] / kv[1]["answers"], default=None)
        named = (f"<li>AI마다 많이 다릅니다. {esc(most[0])}은 답의 {most[1]['money'] / most[1]['answers']:.0%}에 금액을 적었습니다.</li>" if most else "")
        first = f"<h2>{bare_text(talk)}</h2>{tally(talk)}" if talk["clear"] else "<h2>금액을 적은 답과 적지 않은 답</h2>"
        second = f"<h2>{esc(praise_text(praise['rows'][0]))}</h2>" if praise["clear"] else "<h2>되풀이된 칭찬</h2>"
        content = f"""{first}
<div class="wide"><table><thead><tr><th scope=col>AI</th><th scope=col>답</th><th scope=col>금액을 적은 답</th><th scope=col>싸거나 적당하다고 한 답</th><th scope=col>그중 금액 없음</th></tr></thead><tbody>{rows}</tbody></table></div>{origin}
<ul><li>분모는 동네 {sum(bool(p['answers']) for p in site['places'])}곳에서 “○○ 미용실 추천해 줘”라고 물어 받은 답 {talk['answers']}개입니다.</li>
<li>“합리적”, “가성비”, “저렴”, “착한 가격” 같은 말로 가게나 동네 미용실을 소개한 답을 싸거나 적당하다고 한 답으로 셌습니다. “가성비 등 원하는 조건에 따라”처럼 기준을 늘어놓은 문장, 할인받는 요령, “저렴하지 않다”는 문장은 뺐습니다.</li>
<li>금액은 답 전체에서 찾았습니다. 커트가 아닌 펌 값이라도 하나 있으면 금액이 있는 답입니다.</li></ul>
{second}
<div class="wide"><table><thead><tr><th scope=col>말</th><th scope=col>미용실</th><th scope=col>동네</th></tr></thead><tbody>{pairs}</tbody></table></div>{origin}
<ul><li>한 가게만 두고 한 문장에서 칭찬과 이름씨가 붙은 말을 셌습니다. 한 가게에 여러 번 나와도 한 번입니다. 시도 전체와 그 안의 구에 함께 나온 가게도 한 번만 셌습니다.</li></ul>
{CHECKED}
<h2>한계</h2>
<ul><li>질문은 값을 묻지 않았습니다. 값을 물었다면 금액을 적었을 수 있습니다. 답에 금액이 없다는 것이지, 일부러 뺐다는 뜻이 아닙니다.</li>
{named}<li>낱말 규칙으로 센 값이라 몇 개는 다르게 셀 수 있습니다. 한 주의 답이라 다른 주에는 달라집니다.</li>
<li>답에 적힌 금액이 맞는지는 확인하지 않았습니다.</li>
<li>AI가 부른 미용실 가운데 착한가격업소와 이름이 같은 곳은 {site['overlap']['total']:,}곳 중 {site['overlap']['same']}곳입니다. 이름만 같고 다른 가게일 수 있습니다.</li></ul>"""
    body = f'<header><p><a href="{root}">커트 얼마예요?</a></p><h1>AI의 말에서 센 것</h1></header><main class="found">{content}<p><a href="{root}">우리 동네 문장 자르러 가기</a></p></main>'
    image = "found" if og.available() and talk["clear"] and not site["sample"] else "home"
    return shell(site, head(site, title, described, "found/", image, root), root, body)


def not_found(site):
    # 어느 깊이의 주소에서든 열리므로 사이트 경로를 앞에 붙인다.
    root = urlsplit(site["url"]).path.rstrip("/") + "/"
    body = f"""<header><h1>아직 없는 동네입니다</h1></header><main class="found">
<p>주소가 바뀌었거나 아직 재지 않는 동네입니다. 지금은 {len(site['places'])}개 동네가 있습니다.</p>
<p><a href="{esc(root)}">첫 화면에서 동네 고르기</a></p></main>"""
    return shell(site, head(site, "없는 동네입니다", "주소를 다시 확인해 주세요.", "404.html", "home", root), root, body)


def sitemap(site):
    paths = ["", "found/"] + [f"{p['slug']}/" for p in site["places"]]
    changed = f"<lastmod>{site['week']}</lastmod>" if site["week"] else ""
    urls = "".join(f"<url><loc>{esc(site['url'])}/{p}</loc>{changed}</url>\n" for p in paths)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')


def robots(site):
    return f"User-agent: *\nAllow: /\nSitemap: {site['url']}/sitemap.xml\n"
