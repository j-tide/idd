# TASK-01：让看板优先展示本地开发状态

- Issue: #97
- Status: done
- Depends on: none
- Test: tests/test_board_events.py、tests/test_monitor_and_board.py、tests/test_worktree_cleanup.py

## 任务范围

修复重连时远端首轮同步挡住本地状态、干净新工作树受远端 Issue 缓存影响，以及手动同步超时后本地数据不更新三条路径。

## 验收标准

- [x] 重连期间立即应用最新本地状态，按仓库保留等待首轮远端扫描时仍可用的远端卡片。
- [x] 新建的干净 Issue 工作树在正常采集时先进入开发中，已合入的工作树保留原有归类。
- [x] 手动同步先显示本地结果，随后反馈远端同步结果或超时。
- [x] 四项新增回归用例覆盖三条路径，并通过本地验证。

## 验证方式

- Command: `python3 -m unittest discover -s tests -v`
- Command: `python3 scripts/release.py --check`
- Expected: 回归用例和版本一致性检查通过。

## 执行结果

- Outcome: passed
- Notes: 本任务的四项回归通过。原有 macOS 套接字测试的波动留在验证记录，项目整套测试由 PR 的 Ubuntu CI 再次验证。

### 验证记录

| 日期 / 修订 | 命令或操作 | 实际结果 | 证据 |
| --- | --- | --- | --- |
| 2026-12-05 / 06c0359 | 在修复前的 Git 快照运行四项新增回归 | 4 项均触发异常或断言失败 | `tests/test_board_events.py`、`tests/test_monitor_and_board.py` |
| 2026-12-05 | `python3 -m unittest discover -s tests -v -k test_manual_sync_applies_local_snapshot_before_reporting_remote_timeout -k test_reconnect_applies_local_changes_while_remote_rows_are_pending -k test_board_local_refresh_reads_tasks_without_waiting_on_forge -k test_clean_new_worktree_appears_before_forge_issue_cache_refreshes` | 4 项通过 | 覆盖重连、工作树出现、手动同步次序、零缓存和远端超时 |
| 2026-12-05 | `python3 -m unittest discover -s tests -v` | 148 项中 147 项通过。原有连接中断用例在 macOS 上出现连接重置 | 修复前的 `06c0359` 单独复跑同一用例也出现连接重置和 `EINVAL` |
| 2026-12-05 | `python3 scripts/release.py --check` 与 `git diff --check` | 通过 | v0.0.4 一致 |
