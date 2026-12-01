# TASK-01：卡片底栏分隔线最小间距

- Issue: #95
- Status: done
- Depends on: none
- Test: tests/test_monitor_and_board.py

## 任务范围
- 在 `scripts/web/board.html` 为 `.card > :has(+ .card-foot)` 增加 `margin-bottom: 10px;` 最小下间距，使 `.card-foot` 顶部分隔线在无额外拉伸高度时与上方内容保持 `10px` 对称留白。
- 在 `tests/test_monitor_and_board.py` 新增 `test_board_card_footer_divider_has_minimum_top_spacing` 单元测试校验该 CSS 规则及 `.card-foot` 现有样式契约。
- 不包含：不改动侧边栏或其他组件样式，不移除 `.card-foot` 分隔线。

## 验收标准

- [x] 任务卡片底栏 `.card-foot` 分隔线在无额外拉伸高度时与上方内容保持 `10px` 对称留白
- [x] 新增单元测试校验看板卡片底栏分隔线最小上间距规则，且现有测试全量通过

## 实现注意事项

- 保持 `.card-foot` 原有 `margin-top: auto; padding-top: 10px; border-top: 1px solid var(--border-subtle);`，以继续支持同排卡片拉伸后的底栏对齐。
- `scripts/web/board.html` 中 `.card:active:not(:has(button:active, a:active))` 已使用 `:has()` 选择器。

## 验证方式

- Command: `PYTHONPATH=tests python3 -B -m unittest test_monitor_and_board.TestMonitorAndBoard.test_board_card_footer_divider_has_minimum_top_spacing` 与 `python3 -B -m unittest discover -s tests -v`
- Expected: 针对性测试与全量测试全部通过，无失败或错误。

## 执行结果

- Outcome: passed
- Notes: 已在 `scripts/web/board.html` 增加 `.card > :has(+ .card-foot) { margin-bottom: 10px; }` 并在 `tests/test_monitor_and_board.py` 补充单元测试，针对性与全量测试全部通过。

### 当前阻塞

无。

### 验证记录

| 日期 / 修订 | 命令或操作 | 实际结果 | 证据 |
| --- | --- | --- | --- |
| 2026-12-01 (base `67354ba`) | `PYTHONPATH=tests python3 -B -m unittest test_monitor_and_board.TestMonitorAndBoard.test_board_card_footer_divider_has_minimum_top_spacing` | passed (1/1) | `tests/test_monitor_and_board.py` |
| 2026-12-01 (base `67354ba`) | `python3 -B -m unittest discover -s tests -v` | passed (144/144) | `tests/` 全量测试通过 |
