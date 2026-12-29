"""새 측정 주가 나왔는지 보고, 나왔으면 받아서 만들고 시험한 뒤 gh-pages 에 올린다.

한 단계라도 어긋나면 멈추고, 올라가 있는 사이트는 그대로 둔다. --publish 가 없으면 올리지 않는다.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import genrank
from .build import ROOT, build, load

BRANCH = "gh-pages"
LEAST_QUOTED = 0.6  # 문장을 실은 동네가 이보다 적으면 답의 모양이 바뀐 것으로 보고 멈춘다.


class Stop(RuntimeError):
    """올리지 않고 멈출 까닭."""


def newest_week(client):
    """끝난 지역 측정 가운데 가장 새 주. 도는 중이거나 실패한 주는 보지 않는다."""
    runs = client.get("/runs", scope="regional").get("runs") or []
    return max((r["week_start"] for r in runs if r["status"] == "completed" and r.get("language") in ("ko", None)),
               default="")


def git(*args, cwd=ROOT):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def live_week(repo=ROOT):
    """지금 올라가 있는 자료의 주. 처음이면 빈 글자."""
    git("fetch", "origin", BRANCH, cwd=repo)
    try:
        return json.loads(git("show", f"origin/{BRANCH}:week.json", cwd=repo))["week"]
    except subprocess.CalledProcessError:
        return ""


def check(site, week):
    old = [p["slug"] for p in site["places"] if p["status"] == "ok" and p["week"] != week]
    if old:
        raise Stop(f"{week} 주가 아닌 동네가 있습니다: {', '.join(old[:5])}")
    quoted = sum(bool(p["sentences"]) for p in site["places"])
    if quoted < LEAST_QUOTED * len(site["places"]):
        raise Stop(f"문장을 고른 동네가 {quoted}곳뿐입니다. 답의 모양이 바뀌었는지 봐야 합니다.")


def run_tests():
    commands = [[sys.executable, "-m", "unittest"],
                ["node", "--test", *map(str, sorted((ROOT / "tests" / "js").glob("*.mjs")))]]
    with ThreadPoolExecutor() as pool:
        done = list(pool.map(lambda c: subprocess.run(c, cwd=ROOT, capture_output=True, text=True), commands))
    for result in done:
        if result.returncode:
            raise Stop("시험을 통과하지 못했습니다.\n" + (result.stdout + result.stderr)[-2000:])


def check_secret(folder, key):
    if any(key.encode() in path.read_bytes() for path in folder.rglob("*") if path.is_file()):
        raise Stop("만든 파일에 API 키가 들어 있습니다.")


def publish(dist, week, repo=ROOT):
    """dist 의 내용만 gh-pages 의 새 커밋으로 올린다. 그사이 다른 커밋이 올라갔으면 git 이 거절한다."""
    git("fetch", "origin", BRANCH, cwd=repo)
    with tempfile.TemporaryDirectory() as folder:
        tree = Path(folder) / "site"
        git("worktree", "add", "--detach", str(tree), f"origin/{BRANCH}", cwd=repo)
        try:
            git("rm", "-r", "-q", "--ignore-unmatch", ".", cwd=tree)
            shutil.copytree(dist, tree, dirs_exist_ok=True)
            git("add", "-A", cwd=tree)
            git("commit", "-m", f"{week} 주 측정 자료로 갱신", cwd=tree)
            git("push", "origin", f"HEAD:{BRANCH}", cwd=tree)
        finally:
            git("worktree", "remove", "--force", str(tree), cwd=repo)


def update(key, goodprice, site_url, per_minute=10, push=False, log=print):
    send = genrank.http_transport(key)
    week, live = newest_week(genrank.Client(send, per_minute)), live_week()
    if not week or week <= live:
        log(f"새로 끝난 측정 주가 없습니다. 올라가 있는 주: {live or '없음'}")
        return False
    log(f"새 측정 주 {week} 를 받습니다.")
    kept = genrank.cached_transport(send, ROOT / "build" / f"raw-{week}")
    data = genrank.collect(genrank.Client(kept, per_minute), "live")
    site = build(data, load(goodprice), ROOT / "dist", site_url)
    check(site, week)
    check_secret(ROOT / "dist", key)
    run_tests()
    if push:
        publish(ROOT / "dist", week)
        log(f"{week} 주를 {BRANCH} 에 올렸습니다.")
    else:
        log("dist/ 까지만 만들었습니다. 올리려면 --publish 를 붙입니다.")
    return True
