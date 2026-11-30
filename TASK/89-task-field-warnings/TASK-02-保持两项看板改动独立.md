# TASK-02：保持两项看板改动独立

- Issue: 89-task-field-warnings
- Status: done
- Depends on: TASK-01
- Test: tests/test_monitor_and_board.py、tests/test_board_events.py

## 任务范围

完整检查发现 #88 和本 Issue 在三个相同位置插入了相互独立的代码。调整本次新增的样式、函数和用例的声明位置，使两个 PR 可按任意顺序验收和合入。

## 验收标准

- [x] 本 Issue 基于 main 独立提交，和 #88 的 Git 合并预演通过。
- [x] 被移动的样式、函数和测试的内容保留，定向测试通过。

## 验证方式

- Command: `git merge-tree --write-tree HEAD origin/feat/87-radar-repo-monitoring`
- Command: `python3 -m unittest discover -s tests -p 'test_monitor_and_board.py' -k task_field_warnings` 和 SSE 测试
- Expected: 无冲突；真实 HTTP 和 SSE 用例通过。

## 执行结果

- Outcome: passed

### 验证记录

| 日期 | 命令或操作 | 实际结果 |
| --- | --- | --- |
| 2026-11-30 | `git merge-tree --write-tree` 预演合并 #88 | 初次 2 文件出现冲突；移动 3 个声明块后无冲突，未改变任何远端引用 |
| 2026-11-30 | 定向 HTTP 用例、SSE 套件、`node --check`、`git diff --check` | 7 项测试通过，脚本和差异检查通过 |
