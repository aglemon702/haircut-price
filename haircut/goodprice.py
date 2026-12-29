"""행정안전부 착한가격업소 현황(공공데이터포털 3045247)을 받아 미용업만 정리한다."""
import csv
import io
import json
import re
import urllib.parse
import urllib.request

from .menus import clean, parse_price

PAGE = "https://www.data.go.kr/data/3045247/fileData.do"
BASE = "https://www.data.go.kr"
COLUMNS = {"시도", "시군", "업종", "업소명", "주소", "메뉴1", "가격1"}


class SourceError(RuntimeError):
    pass


def _open(url, data=None):
    request = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def find_file(page_html):
    """안내 페이지에서 지금 올라와 있는 파일의 식별자와 기준일을 읽는다."""
    detail = re.search(r"fn_fileDataDown\('3045247',\s*'(uddi:[0-9a-f-]+)'", page_html)
    name = re.search(r'"alternateName":"[^"]*_(\d{4})(\d{2})(\d{2})"', page_html)
    if not detail or not name:
        raise SourceError("공공데이터포털 페이지 모양이 바뀌어 파일을 찾지 못했습니다.")
    return detail.group(1), "-".join(name.groups())


def download(fetch=_open):
    """로그인 없이 CSV 를 받는다. 포털이 사람 확인을 요구하면 우회하지 않고 멈춘다."""
    detail, as_of = find_file(fetch(PAGE).decode("utf-8"))
    query = urllib.parse.urlencode({
        "publicDataPk": "3045247", "publicDataDetailPk": detail,
        "atchFileId": "", "fileDetailSn": "1", "publicDataTyCode": "PR0051",
    })
    info = json.loads(fetch(f"{BASE}/tcs/dss/selectFileDataDownload.do?{query}"))
    if info.get("status") is not True:
        raise SourceError("공공데이터포털이 파일 정보를 주지 않았습니다.")
    target = urllib.parse.urlencode(
        {"atchFileId": info["atchFileId"], "fileDetailSn": info["fileDetailSn"]})
    limit = json.loads(fetch(f"{BASE}/cmm/cmm/check-limit.json", target.encode()))
    if limit.get("needCaptcha"):
        raise SourceError("포털이 사람 확인을 요구합니다. 브라우저에서 직접 받아 --csv 로 넘기세요.")
    return fetch(f"{BASE}/cmm/cmm/fileDownload.do?{target}"), as_of


def decode(raw):
    for encoding in ("utf-8-sig", "cp949"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise SourceError("CSV 글자 인코딩을 알 수 없습니다.")


def parse(raw, as_of):
    reader = csv.DictReader(io.StringIO(decode(raw)))
    if not COLUMNS <= set(reader.fieldnames or []):
        raise SourceError("CSV 열 이름이 바뀌었습니다.")
    stores = []
    for row in reader:
        if clean(row["업종"]) != "미용업":
            continue
        menus = []
        for i in range(1, 5):
            name = clean(row.get(f"메뉴{i}"))
            if name:
                menus.append({"name": name, "price": parse_price(row.get(f"가격{i}"))})
        # 연락처 열이 생기더라도 가져오지 않도록 필요한 열만 옮긴다.
        stores.append({
            "sido": clean(row["시도"]), "sigungu": clean(row["시군"]),
            "name": clean(row["업소명"]), "address": clean(row["주소"]), "menus": menus,
        })
    if not stores:
        raise SourceError("미용업이 한 곳도 없습니다.")
    stores.sort(key=lambda s: (s["sido"], s["sigungu"], s["name"], s["address"]))
    return {"source": PAGE, "as_of": as_of, "stores": stores}


def save(data, path):
    """한 줄에 한 업소씩 적어 갱신 때 바뀐 곳이 보이게 한다."""
    rows = ",\n".join(json.dumps(s, ensure_ascii=False) for s in data["stores"])
    head = json.dumps({"source": data["source"], "as_of": data["as_of"]}, ensure_ascii=False)
    path.write_text(f'{head[:-1]}, "stores": [\n{rows}\n]}}\n', encoding="utf-8")
