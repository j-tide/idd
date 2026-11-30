# TASK-01：折叠显示任务缺项

- Issue: 89-task-field-warnings
- Status: done
- Depends on: none
- Test: tests/test_monitor_and_board.py

## 任务范围

在 Radar 汇总缺少必填字段的任务，保留文件、工作树和字段详情，以及终端原有提示。

## 验收标准

- [x] 默认只显示受影响任务数，每个任务文件计一次，零缺项时隐藏。
- [x] 展开后每个任务文件显示一行，列出缺失字段，并可按仓库与工作树区分同名文件。
- [x] 全局与单仓库视图计数正确，实时刷新后更新；其他告警及 CLI 输出照常。

## 验证方式

- Command: `python3 -m unittest discover -s tests -p 'test_monitor_and_board.py' -k task_field_warnings`
- Command: `python3 -m unittest discover -s tests -v`
- Expected: 真实 HTTP 快照正确分离缺项与其他问题；用本地 Chrome 验证默认折叠、展开、切换仓库和实时消除。

## 执行结果

- Outcome: passed

### 验证记录

| 日期 | 命令或操作 | 实际结果 |
| --- | --- | --- |
| 2026-11-30 | `python3 -m unittest discover -s tests -v` | 133 项通过 |
| 2026-11-30 | `python3 -m unittest discover -s tests -p 'test_monitor_and_board.py' -v` | 36 项通过，包括真实 HTTP 同名文件、其他告警及 CLI 回归 |
| 2026-11-30 | Chrome 隔离看板及缓存读取检查 | 默认折叠、键盘展开、文件与字段对应、仓库切换、修复后 SSE 更新、无缺项时隐藏、忽略旧缓存均通过 |
| 2026-11-30 | `python3 scripts/release.py --check`、`git diff --check`、`node --check` | 通过 |
