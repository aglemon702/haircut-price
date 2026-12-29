"""자료 받기와 사이트 만들기 명령."""
import argparse
import json
import os
import sys
from pathlib import Path

from . import genrank, goodprice, sample, update
from .build import ROOT, build, load

GOODPRICE = ROOT / "data" / "goodprice_hair.json"
FETCHED = ROOT / "build" / "genrank.json"


def main():
    parser = argparse.ArgumentParser(prog="python3 -m haircut", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    price = commands.add_parser("goodprice", help="착한가격업소 자료를 새로 받는다")
    price.add_argument("--csv", type=Path, help="브라우저로 직접 받은 CSV")
    price.add_argument("--as-of", help="--csv 를 쓸 때의 기준일 (YYYY-MM-DD)")
    fetch = commands.add_parser("genrank", help="GenRank 자료를 받는다 (GENRANK_API_KEY 필요)")
    fetch.add_argument("--keep", type=Path, metavar="폴더",
                       help="원본 응답을 이 폴더에 두고, 있으면 다시 부르지 않는다")
    make = commands.add_parser("build", help="dist/ 에 사이트를 만든다")
    make.add_argument("--sample", action="store_true", help="GenRank 자리에 예시 자료를 넣는다")
    make.add_argument("--out", type=Path, default=ROOT / "dist")
    weekly = commands.add_parser("update", help="새 측정 주가 나왔으면 받아서 만들고 시험한다")
    weekly.add_argument("--publish", action="store_true", help="시험까지 통과하면 gh-pages 에 올린다")
    args = parser.parse_args()

    if args.command == "goodprice":
        if args.csv and not args.as_of:
            parser.error("--csv 에는 --as-of 가 필요합니다.")
        raw, as_of = (args.csv.read_bytes(), args.as_of) if args.csv else goodprice.download()
        data = goodprice.parse(raw, as_of)
        goodprice.save(data, GOODPRICE)
        print(f"미용업 {len(data['stores']):,}곳, {as_of} 기준")
    elif args.command == "genrank":
        key = os.environ.get("GENRANK_API_KEY", "").strip()
        # 원본을 남겨 둔 폴더가 있으면 키 없이도 규칙만 바꿔 다시 계산할 수 있다.
        if not key and not (args.keep and args.keep.is_dir()):
            sys.exit("GENRANK_API_KEY 환경 변수가 없습니다.")
        per_minute = int(os.environ.get("GENRANK_PER_MINUTE") or 10)
        transport = genrank.http_transport(key)
        if args.keep:
            transport = genrank.cached_transport(transport, args.keep)
        client = genrank.Client(transport, per_minute)
        data = genrank.collect(client, "live", os.environ.get("GENRANK_LEAF") or None)
        FETCHED.parent.mkdir(exist_ok=True)
        FETCHED.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print(f"요청 {client.calls}번")
    elif args.command == "update":
        key, url = (os.environ.get(name, "").strip() for name in ("GENRANK_API_KEY", "SITE_URL"))
        if not key or not url:
            sys.exit("GENRANK_API_KEY 와 SITE_URL 환경 변수가 필요합니다.")
        try:
            update.update(key, GOODPRICE, url, int(os.environ.get("GENRANK_PER_MINUTE") or 10), args.publish)
        except update.Stop as reason:
            sys.exit(f"올리지 않고 멈춥니다: {reason}")
    else:
        if args.sample:
            client = genrank.Client(sample.transport, per_minute=0)
            data = genrank.collect(client, "sample", log=lambda message: None)
        elif FETCHED.exists():
            data = load(FETCHED)
        else:
            sys.exit("GenRank 자료가 없습니다. 먼저 genrank 를 실행하거나 --sample 을 붙이세요.")
        build(data, load(GOODPRICE), args.out, os.environ.get("SITE_URL") or "http://localhost:8000")


if __name__ == "__main__":
    main()
