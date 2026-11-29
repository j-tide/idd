# TASK-02：顶栏布局与浏览器验收

- Issue: #85
- Status: planned
- Depends on: TASK-01
- Test: tests/test_board_events.py、tests/test_monitor_and_board.py，以及真实 Chromium 看板。

## 任务范围

完成紧凑的状态入口、异常标记、设置齿轮及详情面板。保留平台诊断、键盘操作和仅本地模式，更新相关说明。

## 验收标准

- [ ] 正常、平台异常、重连与暂停的提示独立，心跳只更新详情的时间。
- [ ] 窄屏、中英文和减少动态效果可用，手动同步、配置入口可操作。
- [ ] 浏览器端到端验证、项目全量测试和版本校验通过。

## 验证方式

- Command: python3 -m unittest discover -s tests -v 和 python3 scripts/release.py --check，在真实浏览器验证切态、重连、接收来源和弹层操作。
- Expected: 项目回归通过，屏幕上的计数与真实事件一一对应。

## 执行结果

- Outcome: pending
- Notes: 尚未执行。
