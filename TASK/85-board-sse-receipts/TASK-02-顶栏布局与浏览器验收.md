# TASK-02：顶栏布局与浏览器验收

- Issue: #85
- Status: done
- Depends on: TASK-01
- Test: tests/test_board_events.py、tests/test_monitor_and_board.py，以及真实 Chromium 看板。

## 任务范围

完成紧凑的状态入口、异常标记、设置齿轮及详情面板。保留平台诊断、键盘操作和仅本地模式，更新相关说明。

## 验收标准

- [x] 正常、平台异常、重连与暂停的提示独立，心跳只更新详情的时间。
- [x] 窄屏、中英文和减少动态效果可用，手动同步、配置入口可操作。
- [x] 浏览器端到端验证、项目全量测试和版本校验通过。

## 验证方式

- Command: python3 -m unittest discover -s tests -v 和 python3 scripts/release.py --check，在真实浏览器验证切态、重连、接收来源和弹层操作。
- Expected: 项目回归通过，屏幕上的计数与真实事件一一对应。

## 执行结果

- Outcome: passed
- Notes: 顶栏、连接详情和异常入口已按确认方案完成，真实浏览器验收与全量回归通过。

### 验证记录

| 日期 | 环境与操作 | 实际结果 |
| --- | --- | --- |
| 2026-11-29 | `python3 -m unittest discover -s tests -p test_board_events.py -v` | 6 项通过。覆盖快照接收本地时间、首份／更新／重连类型、重复内容、隐藏详情、空闲心跳与手动 HTTP。 |
| 2026-11-29 | macOS Chrome 158，真实 HTTP 服务、隔离 Git 工作树和模拟远端；冷开、同页重载、等待空闲心跳、手动按钮及 R | 缓存首帧显示 28 张卡片及已收 0 次。真实心跳到达只改变详情时间，顶栏和卡片 DOM 变化为 0。两种手动同步均未额外计数。 |
| 2026-11-29 | 修改真实 TASK、暂停与恢复、切换后台标签、停服并在同端口重启 | 界面次数与浏览器观察到的真实 snapshot 帧数一致，数据时间等于浏览器接收时间。暂停和重连保留本页计数，恢复收到补发，旧回调无效。 |
| 2026-11-29 | 模拟 GitLab HTTP 502、仅本地模式、中英文与 360px 窄屏，切换深浅色及减少动态效果 | SSE 已连接与 GitLab 告警同时呈现，详情显示错误。本地模式可手动刷新。窄屏无横向溢出，减少动效时无快照高亮动画。 |
| 2026-11-29 | 键盘与焦点 | 首次测试探针只发 Enter 键码，浏览器未激活按钮。补全真实 Enter 文本后验证可展开；Escape 返回原入口，Tab 可移出且面板收起，齿轮能打开配置。 |
| 2026-11-29 | 开发分支推送 | 首次直连 GitHub 出现 HTTP/2 传输错误及空响应，经本机已有系统代理以常规快进推送成功。 |
| 2026-11-29 | `python3 -m unittest discover -s tests -v`；最终样式调整后运行 `PYTHONPATH=tests python3 -m unittest test_board_events test_monitor_and_board -v` 并重跑 Chrome 场景 | 全量 132 项通过（195.185 秒），最终看板回归 41 项通过（42.889 秒），浏览器各场景通过。 |
| 2026-11-29 | `python3 scripts/release.py --check` 与 `git diff --check origin/main` | v0.0.4 版本一致，差异检查通过。 |
