# Halcyon Roadmap

## v0.5.0 — Universal Harness API & Zero-Cursor-Steal Background Mode ✅

### 1. 通用标准接口（适配任何模型与 Agent Harness）
- [x] **MCP Server（`halcyon.py mcp`）**：零依赖实现标准 MCP `stdio` 与 `127.0.0.1` HTTP JSON-RPC 传输层，暴露 8 个标准工具并复用脱敏、`User Wins`、`Fair()` 与月度预算。
- [x] **本地 OpenAI-Compatible REST Bridge（`halcyon.py serve --port 18421`）**：仅监听 `127.0.0.1`（Bearer token 存 `~/.halcyon/server.token`），提供 `/health`、`/v1/tools`、`/v1/execute`、`/v1/frame`、`/v1/usage`、`/v1/steer`、`/v1/stop`、`/mcp`。
- [x] **开箱即用的模型 Preset（`config.json` `"preset"`）**：内置 `gemini`、`deepseek`、`minimax`、`kimi`、`qwen`、`openai`、`anthropic`、`ollama`，修复 `tool_choice` 字符串兼容性，并提供 `halcyon.py init-config`。
- [x] **独立 Python 包与 Antigravity Plugin 打包**：`pyproject.toml`、`plugin.json`、`mcp_config.json`、`scripts/mcp-launcher.mjs`、`rules/AGENTS.md`、`skills/halcyon/SKILL.md` 及 512×512 透明底二次元翠鸟徽标 `assets/logo.png`。

### 2. 彻底后台零抢鼠标（Zero-Cursor-Steal Mode）
- [x] **Windows 后台输入通道（`--background` / `"background": true`）**：优先走 Win32 `PostMessage` + `PrintWindow` 非抢焦点抓帧，完全不移动物理鼠标指针。
- [x] **低变化降级提示与自适应循环**：连续 2 轮 `change < 0.5` 自动提示切换前台归位光标 + `User Wins` 模式；根据变化幅度动态调节循环间隔。

### 3. 安全与版本兼容红线
- [x] 保持 `NEVER`（微信/企业微信）、`AntiCheat`（`Fair()`）、密码框/支付确认与 `AQ.`/`AIza`/`sk-` 脱敏规则默认开启；共用本地 `usage.json` 与 `config.json`。

## v0.6.0 — Horizon
- [ ] **流式视觉与语音协作（Live API WebSocket）**：当 `bidiGenerateContent` 在账号对应的 API 版本正式开放后，接入持续视频帧与 `toolCall` 流式响应，并将语音指令直通 `steer`。
- [ ] **macOS 后台输入增强**：探索非抢焦点的 `CGEventPostToPid` 与辅助功能消息通道。
- [ ] **Marketplace 深链与正式徽章**：通过官方合作伙伴表单审核上架后，在 `README.md` 补充 `antigravity://` 一键安装深链。
