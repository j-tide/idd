"""Real Git checks for worktree removal after a remote merge was observed."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from command_runner import IddError
from repository_lock import MAIN_GIT_LOCK, repo_file_lock
from worktree_cleanup import cleanup_worktree


class TestWorktreeCleanup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.main = Path(tmp.name).resolve() / "repo"
        self.root = self.main.parent / "managed"
        self.path = self.root / "42-change"
        self.branch = "feat/42-change"
        subprocess.run(["git", "init", "-b", "main", str(self.main)], check=True, capture_output=True)
        self.git(self.main, "config", "user.name", "Tester")
        self.git(self.main, "config", "user.email", "test@example.com")
        self.git(self.main, "commit", "--allow-empty", "-m", "base")
        self.git(self.main, "worktree", "add", "-b", self.branch, str(self.path))
        self.merged = [{
            "number": 7, "state": "MERGED", "headRefName": self.branch,
            "headRefOid": self.git(self.path, "rev-parse", "HEAD"),
        }]

    def git(self, path, *args):
        return subprocess.run(["git", "-C", str(path), *args], check=True, text=True, capture_output=True).stdout.strip()

    def remove(self, *, dry_run=False):
        return cleanup_worktree(
            self.main, self.path, self.root, "main", lambda branch, head: self.merged,
            ref_prefix="PR #", dry_run=dry_run, expected_branch=self.branch,
        )

    def test_rechecks_local_state_and_keeps_branch(self):
        self.assertEqual(self.remove(dry_run=True).status, "eligible")
        dirty = self.path / "new.txt"
        dirty.write_text("local work", encoding="utf-8")
        self.assertEqual(self.remove().status, "skipped_dirty")
        self.git(self.path, "add", dirty.name)
        self.git(self.path, "commit", "-m", "new work")
        self.assertEqual(self.remove().status, "skipped_unmerged")
        self.git(self.path, "switch", "-c", "fix/99-another-issue")
        self.assertEqual(self.remove().status, "rejected")
        self.assertEqual(dirty.read_text(encoding="utf-8"), "local work")

    def test_dry_run_does_not_create_or_wait_for_a_write_lock(self):
        lock_path = self.main / ".git" / MAIN_GIT_LOCK
        self.assertEqual(self.remove(dry_run=True).status, "eligible")
        self.assertFalse(lock_path.exists())
        with ThreadPoolExecutor(max_workers=1) as pool:
            with repo_file_lock(self.main, MAIN_GIT_LOCK):
                preview = pool.submit(self.remove, dry_run=True)
                self.assertEqual(preview.result(timeout=3).status, "eligible")
        self.assertTrue(self.path.is_dir())

    def test_concurrent_cleanup_is_idempotent(self):
        ready = threading.Barrier(2)

        def remove_once():
            ready.wait(timeout=5)
            return self.remove().status

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [pool.submit(remove_once) for _ in range(2)]
            self.assertCountEqual([f.result(timeout=10) for f in results], ["removed", "already_removed"])
        self.assertFalse(self.path.exists())
        self.assertEqual(self.git(self.main, "rev-parse", self.branch), self.merged[0]["headRefOid"])

    def test_detached_exact_merge_creates_a_local_tag_only_when_removed(self):
        self.git(self.path, "commit", "--allow-empty", "-m", "archive")
        head = self.git(self.path, "rev-parse", "HEAD")
        self.git(self.path, "switch", "--detach", head)
        self.git(self.main, "branch", "-D", self.branch)
        tag = f"idd/archive/{head}"
        seen = []

        def lookup(branch, expected_head):
            self.assertEqual(expected_head, head)
            seen.append(branch)
            return [{**self.merged[0], "headRefOid": head}]

        def cleanup(dry_run=False):
            return cleanup_worktree(self.main, self.path, self.root, "main", lookup, ref_prefix="PR #", dry_run=dry_run)

        self.assertEqual(cleanup(dry_run=True).status, "eligible")
        self.assertEqual(self.git(self.main, "tag", "--list"), "")
        self.git(self.path, "bisect", "start")
        self.assertEqual(cleanup().status, "skipped_busy")
        self.assertTrue(self.path.exists())
        self.git(self.path, "bisect", "reset")
        self.assertEqual(cleanup().status, "removed")
        self.assertEqual(seen, [None, None])
        self.assertEqual(self.git(self.main, "rev-parse", f"refs/tags/{tag}"), head)
        self.assertFalse(self.path.exists())

    def test_claude_worktree_requires_proof_of_its_own_commit(self):
        claude = self.main / ".claude" / "worktrees" / "great-morse"
        branch = "claude/great-morse"
        self.git(self.main, "worktree", "add", "-b", branch, str(claude))
        head = self.git(claude, "rev-parse", "HEAD")
        self.git(self.path, "commit", "--allow-empty", "-m", "unmerged source tip")
        source_head = self.git(self.path, "rev-parse", "HEAD")
        self.git(self.main, "commit", "--allow-empty", "-m", "squash archive")
        squash = self.git(self.main, "rev-parse", "HEAD")
        self.git(self.main, "switch", "--orphan", "new-root")
        self.git(self.main, "commit", "--allow-empty", "-m", "new main history")
        self.git(self.main, "update-ref", "refs/remotes/origin/main", "HEAD")
        record = {"number": 9, "headRefOid": source_head, "state": "MERGED", "baseRefName": "main"}

        def cleanup(change, **kwargs):
            return cleanup_worktree(
                self.main, claude, self.root, "main", lambda branch, head: [change], ref_prefix="MR !", **kwargs,
            )

        self.assertEqual(cleanup(record).status, "skipped_unmerged")
        self.assertEqual(cleanup({**record, "squashCommitOid": squash, "baseRefName": "staging"}).status, "skipped_unmerged")
        self.assertEqual(cleanup({**record, "squashCommitOid": squash, "state": "OPEN"}).status, "skipped_unmerged")
        record["squashCommitOid"] = squash
        self.assertEqual(cleanup(record, dry_run=True).status, "eligible")
        self.assertEqual(cleanup(record).status, "removed")
        self.assertEqual(self.git(self.main, "rev-parse", branch), head)
        self.assertFalse(claude.exists())

    def test_lock_untracked_files_and_changed_confirmation_prevent_cleanup(self):
        self.git(self.main, "worktree", "lock", "--reason", "keep me", str(self.path))
        self.assertEqual(self.remove(dry_run=True).status, "skipped_locked")
        self.assertEqual(self.remove().status, "skipped_locked")
        self.git(self.main, "worktree", "unlock", str(self.path))
        config = self.path / "settings.local"
        config.write_text("user config", encoding="utf-8")
        self.assertEqual(self.remove(dry_run=True).status, "skipped_dirty")
        self.assertEqual(self.remove().status, "skipped_dirty")
        self.assertEqual(config.read_text(encoding="utf-8"), "user config")
        config.unlink()
        result = cleanup_worktree(
            self.main, self.path, self.root, "main", lambda branch, head: self.merged,
            ref_prefix="PR #", expected_head="previous head",
        )
        self.assertEqual(result.status, "rejected")
        self.assertTrue(self.path.is_dir())

    def test_reentrancy_belongs_to_one_thread(self):
        def contender():
            with repo_file_lock(self.path, MAIN_GIT_LOCK, timeout=0.15):
                self.fail("another thread entered the repository lock")

        with ThreadPoolExecutor(max_workers=1) as pool:
            with repo_file_lock(self.main, MAIN_GIT_LOCK):
                with self.assertRaises(IddError) as error:
                    pool.submit(contender).result(timeout=5)
            self.assertEqual(error.exception.exit_code, 3)
