# TASK-02：远端不可访问提示

- Issue: 87-radar-repo-monitoring
- Status: planned
- Depends on: TASK-01
- Test: tests/test_monitor_and_board.py、tests/test_gitlab_forge.py

## 任务范围

识别 GitHub/GitLab 仓库查询失效，显示本地视图、同步详情、重试和移除入口。

## 验收标准

- [ ] 仓库找不到或无权访问时，展示易懂的提示和折叠的诊断信息。
- [ ] 远端 Issue、PR/MR 标记未同步，保留本地任务进度和工作树；普通网络或鉴权失败保持相应状态。
- [ ] 浏览器检验快捷入口、重试、错误和恢复。

## 验证方式

- Command: `python3 -m unittest discover -s tests -v`
- Expected: 所有测试通过，真实隔离看板按验收场景展示。

## 执行结果

- Outcome: pending

### 验证记录

尚未执行。
