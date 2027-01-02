---
name: alcedra
description: Operates desktop apps on macOS and Windows by reading interface text, highlights targets via click-through Guide overlay, supports 4-state low-memory voice daemon, plays non-anti-cheat canvas games, and answers questions about long video files. Exposes bundled MCP tools (alcedra_look, alcedra_do, alcedra_run, alcedra_play, alcedra_watch, alcedra_guide, alcedra_steer, alcedra_usage, alcedra_stop), the lightweight alcedra-pilot subagent, and CLI commands (alcedra doctor, alcedra connect). Use when the user asks to do something inside a desktop app, says 操作电脑、点一下、打开应用、填表、看看界面上写了什么、看视频、总结视频, or invokes /alcedra for quota usage. Don't use for web pages the built-in browser can handle or for WeChat.
---
# Alcedra（v1.0.0-beta）

本地优先的跨平台桌面与 Chrome DOM 自动化插件：**外置硬安全闸门（默认 `Read-Only` + 物理抢占急停 ≤15ms + 独立进程审批弹窗 + 敏感窗口遮罩）**、**点击透传 Guide 标注浮层（`WDA_EXCLUDEFROMCAPTURE`）**、**四态低内存常驻语音骨架（`Idle` / `Listening` / `Thinking` / `Executing`）**，以及**一等公民 MCP 与一键桥接 CLI**。

## 优先调用方式

当作为 Antigravity / MCP Plugin 安装时，优先直接调用内置 MCP 工具（命名空间 `alcedra_alcedra-desktop` / `alcedra-desktop`）：
`alcedra_look`、`alcedra_do`、`alcedra_guide`、`alcedra_run`、`alcedra_play`、`alcedra_watch`、`alcedra_steer`、`alcedra_usage`、`alcedra_stop`。

所有经由 MCP 发起的桌面操作统一经过外置 `SafetyGate`（不可绕过 `Read-Only`、`Guide` 或独立进程审批）。

命令行路径（`ALCEDRA`）：
- 安装为包后直接运行：`alcedra ...`
- 插件脚本路径：`py -3 "<插件目录>/scripts/alcedra.py"`（macOS 用 `python3`）

常用开发者命令：
- `alcedra --version`：输出 `Alcedra 1.0.0-beta`
- `alcedra doctor [--json]`：检查 Python 环境、Windows 权限、音频设备、ONNX 模型就绪状态与 Chrome DOM 连接
- `alcedra connect <claude-code|codex|cursor|antigravity|opencode>`：一键生成或写入对应宿主的 MCP 配置

## 确定性执行与 Chrome DOM

- 目标明确的办公任务优先用本地计划：给 `alcedra_do` 传 `steps` 与非空 `verify`（`ensure` / `assert` / `read`）。核验失败时先观察，切勿盲目重放。
- 用户明确指定独立 Chrome 调试标签页时，`look`、`do`、`run` 可传 `--app Chrome --cdp 端口:标签页ID`（需 Node.js 22+，仅本机 HTTP(S) DOM）。

## 轻量委派：`alcedra-pilot` 子 Agent

在 Antigravity 内需要零 Ollama、零额外 API Key 的多步桌面操作时，优先委派内置的 `alcedra-pilot` 子 Agent（建议 `Gemini Helium (Low)` 或 `Gemini Hydrogen (Low)`），仅用 `alcedra_look`、`alcedra_guide` 与 `alcedra_do` 逐步观察与执行。

## 安全模式与护栏

1. **默认 `Read-Only`**：仅允许感知与问答；点击与输入在模型外置 `SafetyGate` 硬拦截。
2. **`Guide` 模式**：仅通过鼠标穿透浮层标注目标位置（`WDA_EXCLUDEFROMCAPTURE`），绝不自动点击。
3. **`Approval` 模式**：涉及删除、覆盖、外发消息、支付、密码/OTP 或终端命令时，必须由独立子进程弹窗确认。
4. **`Full Auto` 模式**：仅限用户显式手动切换；仍受物理鼠标位移 / 双击 `Esc` ≤15ms 抢占急停、微信/企业微信 `NEVER` 硬拦截与敏感窗口黑名单保护。

## 额度消耗面板（`/alcedra` / `usage`）

调用 `alcedra_usage` 或运行 `alcedra usage --json`（只读本地 `~/.alcedra/usage.json`，不输出任何密钥）。若检测到旧 `~/.halcyon` 目录或 `HALCYON_*` 环境变量，Alcedra 会自动打印一次性迁移提醒并兼容读取。
