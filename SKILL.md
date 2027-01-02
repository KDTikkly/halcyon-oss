---
name: alcedra
description: Operates desktop apps on macOS and Windows by reading interface text, highlights targets via click-through Guide overlay, supports 4-state low-memory voice daemon, plays non-anti-cheat canvas games, and answers questions about long video files. Exposes bundled MCP tools (alcedra_look, alcedra_do, alcedra_run, alcedra_play, alcedra_watch, alcedra_guide, alcedra_steer, alcedra_usage, alcedra_stop), the lightweight alcedra-pilot subagent, and CLI commands (alcedra doctor, alcedra connect). Use when the user asks to do something inside a desktop app, says 操作电脑、点一下、打开应用、填表、看看界面上写了什么、看视频、总结视频, or invokes /alcedra for quota usage. Don't use for web pages the built-in browser can handle or for WeChat.
---
# Alcedra（v1.0.0-beta）

本地优先的跨平台桌面与 Chrome DOM 自动化技能：**外置硬安全闸门（默认 `Read-Only` + 物理抢占急停 ≤15ms + 独立进程审批弹窗 + 敏感窗口遮罩）**、**点击透传 Guide 标注浮层（`WDA_EXCLUDEFROMCAPTURE`）**、**四态低内存常驻语音骨架**，以及**一等公民 MCP 与一键桥接 CLI**。

脚本路径是本文件夹里的 `scripts/alcedra.py`（或安装后的 `alcedra` CLI）：
- Windows：`py -3 "<本文件夹>\scripts\alcedra.py"` 或 `alcedra`
- macOS：`python3 "<本文件夹>/scripts/alcedra.py"` 或 `alcedra`

## 常用命令

- `alcedra --version`：显示 `Alcedra 1.0.0-beta`
- `alcedra doctor [--json]`：环境、权限、音频、ONNX 与 Chrome DOM 诊断
- `alcedra connect <claude-code|codex|cursor|antigravity|opencode>`：一键桥接宿主 MCP 配置
- `alcedra setup`：检查界面操作与 OCR 权限
- `alcedra look --app "<应用>"`：只读查看界面元素
- `alcedra do --app "<应用>" '<JSON计划>'`：执行带 `verify` 的确定性本地计划
- `alcedra mcp` / `alcedra serve`：启动 MCP Server 或本机 `127.0.0.1` REST Bridge

## 安全边界与隐私

详见仓库根目录 [SECURITY.md](SECURITY.md) 与 [PRIVACY.md](PRIVACY.md)：
- 默认 `Read-Only`；`Guide` 模式仅标注不点击；高危操作由独立进程审批弹窗确认。
- 物理鼠标位移或双击 `Esc` 在 ≤15ms 内触发 `CancellationToken` 急停并释放所有按住键鼠。
- 微信/企业微信硬拦截（`NEVER`）；敏感窗口黑名单命中时跳过采集或打码；`Idle`/`Listening` 音频仅本地处理不落盘。
