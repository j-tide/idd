# TASK-02：远端不可访问提示

- Issue: 87-radar-repo-monitoring
- Status: done
- Depends on: TASK-01
- Test: tests/test_monitor_and_board.py

## 任务范围

识别 GitHub/GitLab 仓库查询失效，显示本地视图、同步详情、重试和移除入口。

## 验收标准

- [x] 仓库找不到或无权访问时，展示易懂的提示和折叠的诊断信息。
- [x] 远端 Issue、PR/MR 标记未同步，保留本地任务进度和工作树；普通网络或鉴权失败保持相应状态。
- [x] 右上角图标和连接详情标出无法访问的仓库数量、名称及可展开的同步详情，其他仓库的连接状态继续单独统计。
- [x] 浏览器检验快捷入口、重试、错误和恢复。

## 验证方式

- Command: `python3 -m unittest discover -s tests -v`
- Expected: 所有测试通过，真实隔离看板按验收场景展示。

## 执行结果

- Outcome: passed

### 验证记录

| 日期 | 验证 | 实际结果 |
| --- | --- | --- |
| 2026-11-30 | `python3 scripts/release.py --check` 和 `git diff --check` | 通过 |
| 2026-11-30 | `python3 -m unittest discover -s tests -v` | 首轮 135 项中 134 项通过，1 项为快照 UI 用例。调整刷新按钮更新路径后，该用例所在的 SSE 套件 6 项全部通过。 |
| 2026-11-30 | 看板套件 38 项、最新版本仓库监控与远端失效定向测试 | 通过，覆盖 GitHub GraphQL、GitLab 项目 404、网络与鉴权、全局和单仓根路径 |
| 2026-11-30 | Chrome 实际看板与隔离 Git 仓库 | 右上角状态与展开详情、两项远端指标、本地 TASK、重试恢复、取消、移除失败、移除、重新添加均通过 |
