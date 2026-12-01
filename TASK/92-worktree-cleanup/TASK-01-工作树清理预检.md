# TASK-01 工作树清理预检与执行一致

- Issue: #92
- Status: done
- Depends on: none
- Test: tests/test_worktree_cleanup.py, tests/test_idd_cli.py, tests/test_monitor_and_board.py

## 任务范围

统一看板预检、单项和批量执行与 `idd cleanup` 的判断。支持可以验证合入的 IDD 游离 HEAD 与 Claude 工作树，只移除工作树目录并保留提交引用。

## 验收标准

- [x] 看板提前展示可清理数量和受阻原因。单项和一键清理使用同一份资格，执行前再核对本地状态。
- [x] 受管目录中的游离 HEAD 精确匹配已合入 PR/MR 源提交时，必要时以本地标签保留后移除。
- [x] 已登记的 Claude 工作树有当前或历史主干合入证据时可移除，保留其分支。
- [x] 保护主工作树、锁定工作树、未提交文件及未能验证合入的提交，重复请求安全收敛。

## 验证方式

- Command: `python3 -m unittest discover -s tests -v` 和 `python3 scripts/release.py --check`
- Expected: Git、CLI、HTTP、页面与全量回归通过。

## 执行结果

- Outcome: passed
- Notes: 看板先核验再启用清理按钮。执行时保留提交引用，并重新检查确认时的提交、工作树锁和未提交文件。

### 验证记录

| 日期 | 实际操作 | 结果 | 证据 |
| --- | --- | --- | --- |
| 2026-12-01 | `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v` | 139 项通过 | Git 工作树、CLI、看板 HTTP 与页面交互回归 |
| 2026-12-01 | `python3 scripts/release.py --check` 和 `git diff --check` | 通过 | 版本一致性和改动检查 |
| 2026-12-01 | 用事故中的提交和 GitLab 合入记录在临时克隆重建两个工作树 | 两个预检均通过并可移除，归档标签和 Claude 分支正确指向原提交 | 游离 HEAD 精确匹配和 Claude 历史主干记录各验证一次 |
