"""prune moves plan files and devservers logs of removed worktrees to the work dir's .trash,
and deletes old trash. Runs with HOME and XDG_* in a temp dir (see TempHomeCase)."""
import hashlib
import os
import re
import subprocess
import time
import unittest
from pathlib import Path

import test_instructions_block as base

OLD = time.time() - 10 * 86400


def git(*args, cwd):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True,
                   capture_output=True, stdin=subprocess.DEVNULL)


class PruneTests(base.TempHomeCase):
    def setUp(self):
        super().setUp()
        for k in ("AGENT_PLANS_DIR", "DEVSERVERS_DIR"):
            self._saved.setdefault(k, os.environ.get(k))
            os.environ.pop(k, None)
        self.repo = self.tmp / "proj"
        self.repo.mkdir()
        git("init", "-q", "-b", "main", cwd=self.repo)
        git("commit", "-q", "--allow-empty", "-m", "init", cwd=self.repo)
        self.live_wt = self.tmp / "wt" / "abc-1-live"
        self.gone_wt = self.tmp / "wt" / "abc-2-gone"
        for wt in (self.live_wt, self.gone_wt):
            git("worktree", "add", "-q", "-b", wt.name, str(wt), cwd=self.repo)
        git("worktree", "remove", str(self.gone_wt), cwd=self.repo)
        self.work = self.tmp / "home" / ".local" / "state" / "agent-plans" / "proj"
        self.work.mkdir(parents=True)
        self.pdir = self.tmp / "xdg-state" / "devservers" / re.sub(r"[^A-Za-z0-9]", "-", str(self.repo))

    def plan(self, rel, old=True):
        p = self.work / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x")
        if old:
            os.utime(p, (OLD, OLD))
        return p

    def log(self, worktree, name):
        h = hashlib.sha1(str(worktree).encode()).hexdigest()[:8]
        p = self.pdir / "logs" / f"slug-{h}__{name}"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("log")
        return p

    def prune(self, *args):
        return self.run_cli("prune", "--repo", str(self.repo), *args)

    def trashed(self):
        return sorted(str(p.relative_to(self.work / ".trash")).split("/", 1)[1]
                      for p in (self.work / ".trash").rglob("*") if p.is_file())

    def test_moves_old_files_of_removed_worktrees_only(self):
        gone = self.plan("abc-2-discovery.md")
        scratch = self.plan("debug/abc-2/out.txt")
        os.utime(scratch.parent, (OLD, OLD))
        keep = [self.plan("abc-1-plan.md"), self.plan("abc-3-discovery.md", old=False), self.plan("notes.md")]
        r = self.prune("--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(gone.exists())
        self.assertFalse(scratch.parent.exists())
        self.assertTrue(all(p.exists() for p in keep))
        self.assertEqual(self.trashed(), ["plans/abc-2-discovery.md", "plans/debug/abc-2/out.txt"])

    def test_moves_devservers_logs_of_removed_worktrees(self):
        gone = [self.log(self.gone_wt, "dev.log"), self.log(self.gone_wt, "dev.log.1")]
        keep = [self.log(self.live_wt, "dev.log"), self.log(self.repo, "dev.log")]
        r = self.prune("--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(any(p.exists() for p in gone))
        self.assertTrue(all(p.exists() for p in keep))
        self.assertEqual(self.trashed(), sorted(f"devservers/logs/{p.name}" for p in gone))

    def test_dry_run_changes_nothing(self):
        p = self.plan("abc-2-discovery.md")
        r = self.prune("--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("abc-2-discovery.md", r.stdout)
        self.assertTrue(p.exists())
        self.assertFalse((self.work / ".trash").exists())

    def test_refuses_without_yes_when_not_a_terminal(self):
        p = self.plan("abc-2-discovery.md")
        r = self.prune()
        self.assertEqual(r.returncode, 1)
        self.assertIn("--yes", r.stderr)
        self.assertTrue(p.exists())

    def test_deletes_only_old_trash(self):
        stamp = "%Y%m%d-%H%M%S"
        old = self.work / ".trash" / time.strftime(stamp, time.localtime(OLD))
        new = self.work / ".trash" / time.strftime(stamp, time.localtime(time.time() - 86400))
        for d in (old, new):
            (d / "plans").mkdir(parents=True)
        r = self.prune("--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(old.exists())
        self.assertTrue(new.exists())

    def test_nothing_to_prune(self):
        self.plan("abc-1-plan.md")
        r = self.prune("--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("nothing to prune", r.stdout)


if __name__ == "__main__":
    unittest.main()
