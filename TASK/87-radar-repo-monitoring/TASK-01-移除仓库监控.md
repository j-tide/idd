# TASK-01：移除仓库监控

- Issue: 87-radar-repo-monitoring
- Status: done
- Depends on: none
- Test: tests/test_local_state.py、tests/test_monitor_and_board.py

## 任务范围

全局看板单仓库操作菜单、确认框和本地索引持久化，CLI 共用同一状态。

## 验收标准

- [x] 确认后从全局看板和同步范围移除，保留本地文件、工作树和改动。
- [x] 取消或写入失败时保留看板仓库；只接受本机请求和已登记的主工作树路径。
- [x] 看板重启或自动登记后仍保持移除；单仓库可直接查看，显式添加可恢复监控。

## 验证方式

- Command: `python3 -m unittest discover -s tests -p 'test_local_state.py'`
- Command: `python3 -m unittest discover -s tests -p 'test_monitor_and_board.py' -k 'repo_monitoring'`
- Expected: 覆盖持久化、CLI 行为和实际 HTTP 路由，并在隔离看板浏览器中核对操作。

## 执行结果

- Outcome: passed

### 验证记录

| 日期 | 验证 | 实际结果 |
| --- | --- | --- |
| 2026-11-30 | `python3 -m unittest discover -s tests -p 'test_local_state.py'` | 5 项通过 |
| 2026-11-30 | `python3 -m unittest discover -s tests -p 'test_monitor_and_board.py' -k repo_monitoring` | 2 项通过，覆盖真实 HTTP、写入失败和显式恢复 |
| 2026-11-30 | 隔离 Chrome 复核真实看板和本地 Git 工作树 | 取消、模拟保存失败、重新提交、隐藏仓库、保留工作树、显式添加后同步通过 |
