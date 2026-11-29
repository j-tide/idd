# TASK-01：快照与心跳接收记录

- Issue: #85
- Status: done
- Depends on: none
- Test: tests/test_board_events.py、tests/test_monitor_and_board.py

## 任务范围

服务端发送具名空闲心跳。网页在当前 EventSource 的快照回调记录本页次数、浏览器接收时间和快照类型。顶栏显示数据，详情展示最近心跳。

## 验收标准

- [x] 首份、更新和重连续传快照各计一次，手动 HTTP、恢复缓存与心跳单独处理。
- [x] 从零开始等待、断线、暂停和恢复时记录正确，旧连接事件失效。
- [x] 真实 HTTP 流与前端事件生命周期回归通过。

## 验证方式

- Command: python3 -m unittest discover -s tests -p test_board_events.py -v，以及现有看板测试。
- Expected: 接收次数和本地时间只随有效快照变化，空闲心跳可单独读取。

## 执行结果

- Outcome: passed
- Notes: 命名心跳和快照已从真实 HTTP 入口送达。计数位于快照回调，首次和断线后的接收时间取自本机浏览器。

### 验证记录

| 日期 | 命令或操作 | 实际结果 |
| --- | --- | --- |
| 2026-11-29 | `python3 -m unittest discover -s tests -p test_board_events.py -v` | 5 项通过，含两个真实 HTTP 订阅收到空闲心跳、客户端本地时间、原生重连和旧连接事件隔离。 |
| 2026-11-29 | `python3 -m unittest discover -s tests -p test_monitor_and_board.py -v` | 35 项通过，含真实工作树快照流、平台状态及已有看板回归。 |
