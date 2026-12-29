"""HTML 을 만든다. 바깥에서 온 글자는 모두 esc 를 거친다."""
import json
from collections import Counter
from datetime import date
from html import escape
from itertools import groupby
from statistics import median
from urllib.parse import quote, urlsplit

from . import og
from .match import short_sido
from .menus import KINDS

GENRANK = "https://www.genrank.com/"
GOODPRICE = "https://www.data.go.kr/data/3045247/fileData.do"
SHOWN = 10  # GenRank 자료를 통째로 다시 내보내지 않도록 동네마다 보여 주는 수를 묶는다.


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


def pick_button(kind, name, where, address="", prices=None):
    data = {"kind": kind, "name": name, "where": where, "address": address, "prices": prices or {}}
    return (f'<button type="button" class="pick" data-shop="{esc(json.dumps(data, ensure_ascii=False))}" '
            f'aria-label="{esc(name)} 고르기">고르기</button>')


def store_prices(store):
    return {k: {"price": m["price"], "name": m["name"]} for k, m in store["prices"].items() if m}


def store_row(place, store, town=None):
    prices = store_prices(store)
    cut = prices.get("cut")
    attrs = "".join(f' data-{k}="{v["price"]}" data-{k}-name="{esc(v["name"])}"'
                    for k, v in prices.items())
    menus = "".join(
        f'<li{f" data-kind={m["kind"]}" if m["kind"] else ""}>{esc(m["name"])} '
        f'<b>{won(m["price"])}</b></li>' for m in store["menus"])
    called = '<span class="tag">AI 답에 같은 이름</span>' if store.get("called") else ""
    where = f"{short_sido(town['sido'])} {town['name']}" if town else full_name(place)
    away = f'<p class="away">{esc(where)}, 약 {town["km"]}km</p>' if town else ""
    return f"""<li class="store"{attrs}{f' data-town="{esc(where)}"' if town else ''}{'' if cut else ' hidden'}>
<div class="line"><h3>{esc(store['name'])}</h3><i></i><p class="price"><span class="menu-name">{esc(cut['name']) if cut else ''}</span> <strong>{won(cut['price']) if cut else ''}</strong></p></div>
{away}{called}<ul class="menus">{menus}</ul>
<p class="where">{esc(store['address'])}</p>
<p class="do">{pick_button('store', store['name'], where, store['address'], prices)}
<a href="{esc(map_link(short_sido(store['sido']), store['sigungu'], store['name']))}" target="_blank" rel="noopener">지도에서 찾기</a></p>
</li>"""


def called_row(place, shop):
    count = f"AI {place['answered']}개 중 {len(shop['models'])}개가 불렀어요: {', '.join(shop['models'])}"
    prices, notes, attrs = {}, "", ""
    quote = shop.get("quote")
    if shop["state"] == "same":
        prices = store_prices(shop["store"])
        attrs = "".join(f' data-{k}="{v["price"]}" data-{k}-name="{esc(v["name"])}"'
                        for k, v in prices.items())
        notes = '<p><span class="tag">가격 공개 업소와 같은 이름</span></p>'
    elif shop["state"] == "unsure":
        notes = '<p class="unsure">비슷한 이름의 가격 공개 업소가 있지만 같은 곳인지 확인 못 함</p>'
    if quote:
        price = won(quote["price"]) + ("부터" if quote["from"] else "")
        said = f'{esc(quote["model"])} 답에 적힌 가격, 확인 안 됨'
        if "cut" in prices:
            said = f'{esc(quote["model"])} 답에는 {esc(quote["name"])} {price}, 확인 안 됨'
        else:
            attrs += f' data-quote="{quote["price"]}" data-quote-name="{esc(quote["name"])}"'
            prices["cut"] = {"price": quote["price"], "name": quote["name"], "quoted": quote["model"]}
        notes += f'<p class="said">{said}</p>'
    cut = prices.get("cut")
    price = (f'<span class="menu-name">{esc(cut["name"])}</span> '
             f'<strong{" class=quoted" if "quoted" in cut else ""}>{won(cut["price"])}</strong>' if cut
             else '<span class="menu-name"></span> <strong class="blank"><span class="sr">가격 모름</span></strong>')
    return f"""<li class="called"{attrs}>
<div class="line"><h3>{esc(shop['name'])}</h3><i></i><p class="price">{price}</p></div>
{notes}<p class="where">{esc(count)}</p>
<p class="do">{pick_button('ai', shop['name'], full_name(place), prices=prices)}
<a href="{esc(map_link(place['sido'], place['label'], shop['name']))}" target="_blank" rel="noopener">지도에서 찾기</a></p>
</li>"""


def shown_shops(shops):
    """많이 불린 순서로 자르되, 가격을 아는 곳은 뒤에 있어도 먼저 담는다."""
    first = [s for s in shops if s["state"] == "same"] + [
        s for s in shops if s["state"] != "same" and s.get("quote")]
    rest = [s for s in shops if s not in first]
    kept = (first + rest)[:SHOWN]
    return [s for s in shops if s in kept]


def quote_lead(place):
    """가격이 몇 곳이고 어느 AI 의 답에서 나왔는지 밝힌다."""
    models = Counter(s["quote"]["model"] for s in place["shops"] if s.get("quote"))
    total = sum(models.values())
    if not total:
        return "이번 답에는 옮길 만한 커트 가격이 없었습니다."
    top, count = models.most_common(1)[0]
    if count == total:
        source = f"모두 {top} 한 곳의 답입니다." if total > 1 else f"{top}의 답입니다."
    else:
        source = f"그중 {count}곳은 {top}의 답입니다."
    return f"{total}곳은 AI 답에 커트 가격이 적혀 있습니다. {source} 맞는지 확인하지 않은 값입니다."


def called_board(site, place):
    badge = '<span class="sample-tag">예시 자료</span>' if site["sample"] else ""
    lead = ""
    if place["status"] != "ok":
        body = ('<p class="empty">이 동네는 이번 자료를 받지 못했습니다. 다음 갱신 때 다시 받습니다. '
                '가격이 공개된 곳은 그대로 고를 수 있습니다.</p>')
    elif not place["shops"]:
        body = '<p class="empty">이번 주에는 AI가 이 동네 미용실 이름을 대지 않았습니다.</p>'
    else:
        shown = shown_shops(place["shops"])
        rest = len(place["shops"]) - len(shown)
        lead = (f'<p class="lead" data-for="cut">{esc(quote_lead(place))}</p>'
                '<p class="lead" data-for="other" hidden>AI 답에서는 커트 가격만 옮겼습니다.</p>')
        body = f'<ul id="shops">{"".join(called_row(place, s) for s in shown)}</ul>'
        if rest:
            body += f'<p class="more-note">이 밖에 {rest}곳이 더 불렸습니다.</p>'
    week = f"{day(place['week'])}에 시작한 주 측정. " if place["week"] else ""
    return f"""<section class="board ai" aria-labelledby="ai-title">
<h2 id="ai-title">AI가 부른 미용실 {badge}</h2>
{lead}{body}
<p class="source">{week}AI가 언급한 횟수이며 품질 순위가 아닙니다. 출처: <a href="{GENRANK}" target="_blank" rel="noopener">GenRank.com</a></p>
</section>"""


def price_board(site, place):
    has_cut = any(s["prices"]["cut"] for s in place["stores"])
    if place["stores"]:
        none = "이 동네에는 커트 가격이 공개된 곳이 없습니다."
    elif place["compared"]:
        none = "이 동네 착한가격업소에는 커트, 펌, 염색 가격이 적힌 곳이 없습니다."
    else:
        none = "이 동네에는 가격이 공개된 착한가격업소 미용실이 없습니다."
    near = ""
    if place["near"]:
        rows = "".join(store_row(place, s, town) for town in place["near"] for s in town["stores"])
        near = f"""<div id="near"{' hidden' if has_cut else ''}>
<h2>가까운 동네의 예산 안 미용실</h2>
<p class="lead">거리는 동네 중심 사이의 직선거리입니다.</p>
<ul id="near-stores">{rows}</ul></div>"""
    note = f'<p class="note">{esc(place["note"])}</p>' if place["note"] else ""
    return f"""<section class="board open" aria-labelledby="open-title">
<h2 id="open-title">가격이 공개된 미용실</h2>
<p class="lead" id="count" aria-live="polite">정부와 지자체가 지정한 착한가격업소입니다.</p>
{note}<p class="empty" id="none"{' hidden' if has_cut else ''}>{none}</p>
<ul id="stores">{"".join(store_row(place, s) for s in place["stores"])}</ul>
<button type="button" id="more" hidden></button>
{near}
<p class="source">{day(site['as_of'])} 기준 가격입니다. 가기 전에 전화로 확인하세요. 출처: <a href="{GOODPRICE}" target="_blank" rel="noopener">행정안전부 착한가격업소 현황</a></p>
</section>"""


def result(site, place):
    return (f'<div id="result" data-slug="{place["slug"]}" data-place="{esc(full_name(place))}" '
            f'data-week="{place["week"] or ""}">{price_board(site, place)}{called_board(site, place)}</div>')


def region_options(site, current):
    groups = []
    for sido, places in groupby(site["places"], key=lambda p: p["sido"]):
        options = "".join(
            f'<option value="{p["slug"]}"{" selected" if p is current else ""}>{esc(p["label"])}</option>'
            for p in places)
        groups.append(f'<optgroup label="{esc(sido)}">{options}</optgroup>')
    return "".join(groups)


def place_index(site):
    """동네 검색에 쓰는 이름과 별칭."""
    index = [{"slug": p["slug"], "name": full_name(p), "words": [p["label"], *p["aliases"]]}
             for p in site["places"]]
    # </script> 로 빠져나가지 못하게 꺾쇠를 바꿔 적는다.
    text = json.dumps(index, ensure_ascii=False).replace("<", "\\u003c")
    return f'<script type="application/json" id="index">{text}</script>'


def region_links(site, root):
    groups = []
    for sido, places in groupby(site["places"], key=lambda p: p["sido"]):
        links = "".join(f'<li><a href="{root}{p["slug"]}/">{esc(p["label"])}</a></li>' for p in places)
        groups.append(f"<div><h3>{esc(sido)}</h3><ul>{links}</ul></div>")
    return (f'<nav class="places" aria-labelledby="places-title"><h2 id="places-title">'
            f'동네 {len(site["places"])}곳의 요금표</h2><div class="groups">{"".join(groups)}</div></nav>')


def head(site, title, description, path, image, root):
    url = f"{site['url']}/{path}"
    robots = '<meta name="robots" content="noindex">' if site["sample"] else ""
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">{robots}
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="website"><meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{esc(site['url'])}/og/{image}.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#17213f">
<link rel="icon" href="{root}static/icon.svg" type="image/svg+xml">
<link rel="preload" href="{root}static/DoHyeon.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{root}static/style.css?v={site['version']}">"""


PICKED = """<section id="picked" aria-labelledby="picked-title" hidden>
<h2 id="picked-title"><span id="picked-name"></span></h2>
<p id="picked-info"></p>
<div class="steps">
<div><h3>가격 물어보기</h3>
<p id="ask-text"></p>
<button type="button" id="copy">문구 복사</button></div>
<div><h3>지금 내는 값과 비교</h3>
<p class="fields"><label>지금 <input id="now" type="number" inputmode="numeric" min="0" step="1000" placeholder="25000">원</label>
<label id="then-label">여기 <input id="then" type="number" inputmode="numeric" min="0" step="1000">원</label>
<label><input id="weeks" type="number" inputmode="numeric" min="1" max="52" value="5">주마다</label></p>
<p id="yearly" aria-live="polite">지금 내는 값을 적으면 1년 차이를 계산합니다.</p></div>
<div><h3>다음 예약일 잡기</h3>
<p class="fields"><label>날짜 <input id="next" type="date"></label></p>
<button type="button" id="calendar">캘린더 파일 받기</button></div>
</div>
<p><button type="button" id="save">이 기기에 저장</button> <span id="said" role="status"></span></p>
</section>
<section id="saved" aria-labelledby="saved-title" hidden><h2 id="saved-title">저장한 곳</h2><ul id="saved-list"></ul></section>"""


def page(site, place, home):
    root = "./" if home else "../"
    name = full_name(place)
    cuts = [s["prices"]["cut"]["price"] for s in place["stores"] if s["prices"]["cut"]]
    if home:
        title = "커트 얼마예요? 내 예산에 맞는 동네 미용실"
        description = ("동네와 예산을 고르면 가격이 공개된 미용실을 바로 보여 줍니다. "
                       "AI가 부른 미용실과 나란히 놓고 고르세요.")
        heading, path, image = "커트 얼마예요?", "", "home"
    else:
        title = f"{name} 커트 얼마예요? 가격이 공개된 미용실"
        description = (f"{name}에서 커트 가격이 공개된 미용실 {len(cuts)}곳, {won(min(cuts))}부터. "
                       if cuts else f"{name} 미용실. ") + "AI가 부른 미용실과 나란히 놓고 예산에 맞는 곳을 고르세요."
        heading, path, image = f"{name}, 커트 얼마예요?", f"{place['slug']}/", place["slug"]
    if not og.available():
        image = "home"
    banner = ('<p class="sample-banner"><b>예시 자료</b> AI가 부른 미용실 이름은 지어낸 것입니다. '
              '가격이 공개된 미용실은 실제 공공 자료입니다.</p>') if site["sample"] else ""
    finding = f'<p class="finding">{esc(site["finding"])}</p>' if site["finding"] else ""
    cost, quotes = site["cost"], site["quotes"]
    if site["priced_finding"]:
        finding += (f'<p class="caveat">커트값이 양쪽에 3곳 이상씩 있는 동네 {cost["places"]}곳의 값입니다. '
                    '착한가격업소는 원래 값이 싼 곳을 골라 지정하므로, 동네 평균이 아니라 이만큼 싼 곳도 있다는 뜻입니다.</p>')
    middle = (f'{name} 커트 가격의 가운데 값은 {won(round(median(cuts)))}입니다.' if cuts else "")
    overlap = site["overlap"]
    counted = ("" if site["sample"] else
               f'<li>시군구 동네에서 견준 이름은 {overlap["total"]:,}개이고, 이름이 같은 것은 {overlap["same"]:,}개, '
               f'확인하지 못한 것은 {overlap["unsure"]:,}개입니다.</li>')
    if quotes and not site["sample"]:
        model, count = quotes.most_common(1)[0]
        counted += (f'<li>AI 답에서 옮긴 커트 가격은 {sum(quotes.values()):,}개이고, 그중 {count:,}개가 {esc(model)}의 답입니다. '
                    '할인이나 첫 방문 가격이라고 적힌 것, 천 원 단위가 아닌 것은 뺐습니다.</li>')
    options = "".join(f'<option value="{k}">{v}</option>' for k, v in KINDS.items())
    return f"""<!doctype html>
<html lang="ko">
<head>
{head(site, title, description, path, image, root)}
</head>
<body data-root="{root}" data-home="{int(home)}" data-sample="{int(site['sample'])}">
{banner}<div class="pole" aria-hidden="true"></div>
<header>
{'' if home else f'<p class="back"><a href="{root}">커트 얼마예요?</a></p>'}
<h1>{esc(heading)}</h1>
{finding}
</header>
<main>
<p id="stale" class="stale" hidden></p>
<form id="ask" action="{root}">
<p class="sentence"><label><span class="sr">동네</span><select id="region" name="r">{region_options(site, place)}</select></label>에서
<label><span class="sr">시술</span><select id="kind" name="menu">{options}</select></label>
<span class="keep"><output id="amount" for="budget">15,000원</output> 안으로</span></p>
<div class="find"><label for="find">동네 이름으로 찾기</label>
<input id="find" type="search" autocomplete="off" placeholder="판교, 홍대, 서면" aria-controls="found">
<ul id="found" hidden></ul><p id="find-none" role="status" hidden></p></div>
<div class="ruler"><div id="dots" class="dots" aria-hidden="true"></div>
<input id="budget" name="budget" type="range" min="3000" max="40000" step="1000" value="15000" aria-label="예산">
<div id="dots-ai" class="dots" aria-hidden="true"></div></div>
<p id="middle">{middle}</p>
<noscript><p class="note">자바스크립트가 꺼져 있어 예산으로 거르지 못합니다. 아래 동네 목록에서 요금표를 볼 수 있습니다.</p></noscript>
</form>
<p id="load-error" class="stale" role="alert" hidden></p>
<div class="boards">
<div id="switch" role="group" aria-label="볼 요금표">
<button type="button" data-view="open" aria-pressed="true">가격 공개 <b></b></button>
<button type="button" data-view="ai" aria-pressed="false">AI가 부른 곳 <b></b></button></div>
{result(site, place)}
</div>
{PICKED}
{region_links(site, root)}
<section class="about" aria-labelledby="about-title"><h2 id="about-title">읽는 법</h2><ul>
<li>공개 가격은 {day(site['as_of'])} 기준입니다. 그 뒤에 바뀌었을 수 있으니 전화로 확인하세요.</li>
<li>예산은 누구나 낼 수 있는 단품 가격으로 견줍니다. 학생이나 어르신 전용 가격, 여러 시술을 묶은 가격은 메뉴에만 적습니다.</li>
<li>AI가 부른 횟수는 품질 순위가 아닙니다. 싼 곳이 더 좋은 곳이라는 뜻도 아닙니다.</li>
<li>두 자료는 같은 시군구 안에서 이름이 똑같을 때만 잇습니다. 이름만 같고 다른 가게일 수 있으니 주소를 확인하세요.</li>
<li>AI 답의 가격은 원문에 적힌 그대로이고 맞는지 확인하지 않았습니다. 여럿이면 가장 싼 것을 적습니다.</li>
{counted}</ul></section>
</main>
<footer><p>출처: <a href="{GENRANK}" target="_blank" rel="noopener">GenRank.com</a>, <a href="{GOODPRICE}" target="_blank" rel="noopener">행정안전부 착한가격업소 현황</a>. 고른 곳은 이 기기에만 저장됩니다.</p></footer>
{place_index(site)}
<script type="module" src="{root}static/app.js?v={site['version']}"></script>
</body>
</html>
"""


def not_found(site):
    # 어느 깊이의 주소에서든 열리므로 사이트 경로를 앞에 붙인다.
    root = urlsplit(site["url"]).path.rstrip("/") + "/"
    return f"""<!doctype html>
<html lang="ko"><head>{head(site, "없는 동네입니다", "주소를 다시 확인해 주세요.", "404.html", "home", root)}</head>
<body><div class="pole" aria-hidden="true"></div><header><h1>아직 요금표가 없는 동네입니다</h1></header>
<main><p><a href="{esc(root)}">첫 화면에서 동네 고르기</a></p></main></body></html>
"""


def sitemap(site):
    paths = [""] + [f"{p['slug']}/" for p in site["places"]]
    urls = "".join(f"<url><loc>{esc(site['url'])}/{p}</loc></url>\n" for p in paths)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')


def robots(site):
    return f"User-agent: *\nAllow: /\nSitemap: {site['url']}/sitemap.xml\n"
