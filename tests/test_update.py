import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from haircut import genrank, update


def sh(*args, cwd):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class Weeks(unittest.TestCase):
    def newest(self, runs):
        def send(path, params):
            self.assertEqual((path, params), ("/runs", {"language": "ko", "scope": "regional"}))
            return 200, {}, json.dumps({"meta": {}, "runs": runs}).encode()
        return update.newest_week(genrank.Client(send, per_minute=0))

    def test_only_completed_weeks_count(self):
        run = {"scope": "regional", "language": "ko"}
        self.assertEqual(self.newest([
            {**run, "week_start": "2027-01-10", "status": "running"},
            {**run, "week_start": "2027-01-03", "status": "completed"},
            {**run, "week_start": "2026-12-27", "status": "completed"}]), "2027-01-03")
        self.assertEqual(self.newest([]), "")

    def test_check_stops_on_old_or_thin_data(self):
        good = {"slug": "a", "status": "ok", "week": "2027-01-03", "sentences": [1]}
        update.check({"places": [good]}, "2027-01-03")
        for bad in ({**good, "week": "2026-12-27"}, {**good, "sentences": []}):
            with self.assertRaises(update.Stop):
                update.check({"places": [bad]}, "2027-01-03")

    def test_secret_in_output_stops(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "a.html").write_text("grk_test")
            with self.assertRaises(update.Stop):
                update.check_secret(Path(folder), "grk_test")


class Publish(unittest.TestCase):
    """실제 저장소가 아니라 임시 저장소에 올려 본다."""

    def test_replaces_only_the_pages_branch(self):
        with tempfile.TemporaryDirectory() as folder:
            home, repo, dist = (Path(folder) / n for n in ("origin", "repo", "dist"))
            home.mkdir()
            sh("init", "-q", "--bare", "-b", "main", cwd=home)
            sh("clone", "-q", str(home), str(repo), cwd=folder)
            sh("config", "user.name", "t", cwd=repo)
            sh("config", "user.email", "t@example.invalid", cwd=repo)
            (repo / "old.html").write_text("old")
            sh("add", "-A", cwd=repo)
            sh("commit", "-q", "-m", "a", cwd=repo)
            sh("push", "-q", "origin", "HEAD:main", "HEAD:gh-pages", cwd=repo)
            main = sh("rev-parse", "main", cwd=home)
            self.assertEqual(update.live_week(repo), "")
            dist.mkdir()
            (dist / "week.json").write_text('{"week": "2027-01-03"}')
            update.publish(dist, "2027-01-03", repo)
            self.assertEqual(update.live_week(repo), "2027-01-03")
            self.assertEqual(sh("ls-tree", "--name-only", "gh-pages", cwd=home), "week.json")
            self.assertEqual(sh("rev-parse", "main", cwd=home), main)
            self.assertEqual(sh("rev-list", "--count", "gh-pages", cwd=home), "2")  # 앞 커밋이 남는다
            self.assertEqual(sh("worktree", "list", cwd=repo).count("\n"), 0)
