# TASK-01 看板默认跟随系统

- Issue: #91
- Status: done
- Depends on: none
- Test: tests/test_appearance.py、tests/test_monitor_and_board.py、Chrome 真实看板

## 任务范围

在首屏绘制前决定当前外观，提供供两个页面复用的主题选择和本机外观读取。将看板原按钮接入三态切换。

## 验收标准

- [x] 本机 Mac 浅色、浏览器深色时，看板首屏为浅色。其他设备使用浏览器外观。
- [x] 切换系统后页面自动更新。手选外观在刷新后保留，切回跟随系统能恢复实时更新。
- [x] 显示器、太阳和月亮表示当前模式，中英文提示和收起侧栏后的无障碍名称说明下一步。

## 验证方式

运行针对主题的自动化测试和现有看板测试。浏览器验证首屏、系统与浏览器外观冲突、按钮轮换、刷新和语言切换。

## 执行结果

- Outcome: passed
- Notes: 本机外观在首屏前生效，独立的同源事件流仅在本机、页面可见且跟随系统时连接。

### 验证记录

| 日期 | 命令或操作 | 实际结果 | 证据 |
| --- | --- | --- | --- |
| 2026-12-01 | `python3 -m unittest discover -s tests -p 'test_appearance.py' -v` | 3 项通过 | 真实 HTTP 首屏、单连接收到深浅变化、非本机浏览器偏好、三态按钮 |
| 2026-12-01 | `python3 -m unittest discover -s tests -p 'test_monitor_and_board.py' -v` | 首轮 1 项失败，改用可关闭的外观事件流后 39 项通过 | 保留既有看板空闲不轮询的回归约束 |
| 2026-12-01 | Chrome 打开工作树版 `idd board --current-only --local-only` | 通过 | macOS Aqua、浏览器模拟深色，正文解析前已选浅色。真实点击三态、刷新、切英文、折叠侧栏和旧偏好均正确，注入深浅事件后可实时更新 |
