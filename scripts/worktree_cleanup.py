"""Shared preview and removal of Git worktrees with verified merge evidence."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
import re
from typing import Any

from command_runner import IddError, run_cmd
from git_worktrees import list_worktrees, read_git
from naming import BRANCH_PREFIXES
from repository_lock import MAIN_GIT_LOCK, repo_file_lock


@dataclass(frozen=True)
class CleanupResult:
    status: str
    path: Path
    message: str = ""
    branch: str = ""
    ref: str = ""
    head: str = ""


@dataclass(frozen=True)
class CleanWorktree:
    branch: str
    head: str

    @property
    def detached(self) -> bool:
        return self.branch == "(detached)"


def _is_claude_worktree(main: Path, path: Path, branch: str) -> bool:
    return path.parent == main / ".claude" / "worktrees" and branch.startswith("claude/")


def cleanup_scope_error(main: Path, path: Path, branch: str, managed_root: Path) -> str:
    if path == main:
        return "禁止清理主工作树目录"
    if not branch or (
        path.parent != managed_root
        and not branch.startswith(BRANCH_PREFIXES)
        and not _is_claude_worktree(main, path, branch)
    ):
        return "工作树超出清理范围"
    return ""


def _inspect_worktree(
    main: Path, path: Path, managed_root: Path, inventory: list[dict[str, str]] | None = None,
) -> CleanWorktree | CleanupResult:
    if inventory is None:
        try:
            inventory = list_worktrees(main, timeout=10.0)
        except ValueError as exc:
            return CleanupResult("error", path, str(exc))
    entry = next((wt for wt in inventory if Path(wt["path"]).resolve() == path), None)
    if entry is None:
        if not path.exists():
            return CleanupResult("already_removed", path, "工作树目录已不存在")
        return CleanupResult("rejected", path, "目标目录不属于该仓库的活动工作树")

    branch = entry.get("branch", "")
    error = cleanup_scope_error(main, path, branch, managed_root)
    if error:
        return CleanupResult("rejected", path, error, branch if path != main else "")
    if "locked" in entry:
        return CleanupResult("skipped_locked", path, "工作树已锁定，无法清理", branch)

    status = read_git(path, ["status", "--porcelain=v1", "--untracked-files=all", "--ignore-submodules=none"])
    if status is None or status.returncode:
        return CleanupResult("error", path, "读取工作区状态失败", branch)
    dirty = len(status.stdout.splitlines())
    if dirty:
        return CleanupResult("skipped_dirty", path, f"工作区有 {dirty} 处未提交改动，已跳过清理", branch)
    details = read_git(path, ["rev-parse", "--absolute-git-dir", "--verify", "HEAD"])
    if details is None or details.returncode:
        return CleanupResult("error", path, "读取本地 HEAD 失败", branch)
    git_dir, head = details.stdout.rstrip("\n").rsplit("\n", 1)
    operations = ("rebase-merge", "rebase-apply", "MERGE_HEAD", "BISECT_START", "CHERRY_PICK_HEAD", "REVERT_HEAD", "sequencer")
    if any((Path(git_dir) / name).exists() for name in operations):
        return CleanupResult("skipped_busy", path, "工作树有进行中的 Git 操作，已跳过清理", branch)
    return CleanWorktree(branch, head)


def _in_merged_history(main: Path, head: str, default_branch: str, changes: list[dict[str, Any]]) -> bool:
    # Use the commits created on the target branch, since a squash does not carry
    # the original source commits into the target's history.
    tips = {
        oid
        for change in changes if change.get("baseRefName") == default_branch
        for key in ("mergeCommitOid", "squashCommitOid")
        if (oid := change.get(key)) and re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", oid)
    }
    if head in tips:
        return True
    if not tips:
        return False
    objects = read_git(main, ["cat-file", "--batch-check"], input_text="\n".join(sorted(tips)) + "\n")
    if objects is None or objects.returncode:
        return False
    available = [line.split()[0] for line in objects.stdout.splitlines() if " commit " in line]
    if not available:
        return False
    descendants = read_git(main, ["rev-list", "--max-count=1", "--ancestry-path", *available, f"^{head}"])
    return bool(descendants is not None and descendants.returncode == 0 and descendants.stdout.strip())


def _merge_evidence(
    main: Path,
    path: Path,
    candidate: CleanWorktree,
    default_branch: str,
    find_merged: Callable[[str | None, str], list[dict[str, Any]] | None],
    ref_prefix: str,
) -> CleanupResult:
    branch, head = candidate.branch, candidate.head
    claude = _is_claude_worktree(main, path, branch)
    if claude:
        on_main = read_git(main, ["merge-base", "--is-ancestor", head, f"refs/remotes/origin/{default_branch}"])
        if on_main is not None and on_main.returncode == 0:
            return CleanupResult("eligible", path, branch=branch, ref=f"origin/{default_branch}", head=head)

    records = find_merged(None if candidate.detached or claude else branch, head)
    if records is None:
        return CleanupResult("unverified", path, "暂时无法核验远端合入记录", branch, head=head)
    merged = [change for change in records if change.get("state") == "MERGED"]
    match = next((
        change for change in merged
        if change.get("headRefOid") == head
        and (candidate.detached or claude or change.get("headRefName") == branch)
        and (not claude or change.get("baseRefName") == default_branch)
    ), None)
    if match is not None:
        return CleanupResult("eligible", path, branch=branch, ref=f"{ref_prefix}{match['number']}", head=head)
    if claude and _in_merged_history(main, head, default_branch, merged):
        return CleanupResult("eligible", path, branch=branch, ref=f"{default_branch} 历史", head=head)
    if merged and not (claude or candidate.detached):
        message = f"本地 HEAD ({head[:7]}) 与已合入 PR/MR 的 headRefOid 不一致，已跳过清理"
    else:
        message = f"未找到提交 {head[:7]} 已合入的记录，已跳过清理"
    return CleanupResult("skipped_unmerged", path, message, branch, head=head)


def _preserve_detached_head(main: Path, head: str) -> str:
    references = run_cmd([
        "git", "-C", str(main), "for-each-ref", "--contains", head, "--count=1",
        "--format=%(refname)", "refs/heads", "refs/tags",
    ])
    if references.stdout.strip():
        return "保留已有的本地提交引用"
    tag = f"idd/archive/{head}"
    run_cmd(["git", "-C", str(main), "tag", "--no-sign", tag, head])
    return f"保留本地标签 {tag}"


def cleanup_worktree(
    main: Path,
    path: Path,
    managed_root: Path,
    default_branch: str,
    find_merged: Callable[[str | None, str], list[dict[str, Any]] | None],
    *,
    ref_prefix: str,
    dry_run: bool = False,
    inventory: list[dict[str, str]] | None = None,
    expected_head: str | None = None,
    expected_branch: str | None = None,
) -> CleanupResult:
    """Use the same eligibility checks for preview and execution, then recheck under the write lock."""
    candidate = _inspect_worktree(main, path, managed_root, inventory)
    if isinstance(candidate, CleanupResult):
        return candidate
    if (expected_head is not None and candidate.head != expected_head) or (
        expected_branch is not None and candidate.branch != expected_branch
    ):
        return CleanupResult("rejected", path, "工作树分支或提交已变更，请重新核验", candidate.branch)

    evidence = _merge_evidence(main, path, candidate, default_branch, find_merged, ref_prefix)
    if evidence.status != "eligible" or dry_run:
        return evidence

    try:
        with repo_file_lock(main, MAIN_GIT_LOCK, owner_info={"command": "cleanup", "branch": candidate.branch}):
            current = _inspect_worktree(main, path, managed_root)
            if isinstance(current, CleanupResult):
                return current
            if current != candidate:
                return CleanupResult("rejected", path, "工作树分支或提交已变更，请重新核验", current.branch)
            preserved = _preserve_detached_head(main, current.head) if current.detached else f"保留分支 {current.branch}"
            run_cmd(["git", "-C", str(main), "worktree", "remove", str(path)])
            return replace(evidence, status="removed", message=f"已移除工作树目录（{preserved}）")
    except (IddError, OSError) as exc:
        return replace(evidence, status="error", message=str(exc))
