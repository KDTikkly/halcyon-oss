# Halcyon Roadmap

## v0.5.0 — Universal Harness API & Zero-Cursor-Steal Background Mode

### 1. 通用标准接口（适配任何模型与 Agent Harness）
目标：不再局限于 Antigravity 技能，让 **DeepSeek、MiniMax、Kimi、Claude Code、Codex、OpenAI Agents、LangGraph、CrewAI 及任意开源 Harness** 都能直接调用 Halcyon。

- **MCP Server（`halcyon.py mcp`）**：
  - 零第三方依赖实现标准 MCP `stdio`（及可选 `127.0.0.1` Streamable HTTP）传输层。
  - 暴露标准工具：`halcyon_look`、`halcyon_do`、`halcyon_run`、`halcyon_play`、`halcyon_watch`、`halcyon_steer`、`halcyon_usage`、`halcyon_stop`。
  - 复用现有的隐私脱敏（`Mask`）、`User Wins` 让权、反作弊 `Fair()` 与月度预算拦截。
- **本地 OpenAI-Compatible REST Bridge（`halcyon.py serve --port 18421`）**：
  - 仅监听 `127.0.0.1`（默认随机 bearer token 保护），提供 `/v1/tools`（OpenAI Function Calling JSON Schema）、`/v1/execute`、`/v1/frame`、`/v1/usage`、`/v1/steer`。
  - 方便任何语言或自研 Agent Framework 通过标准 HTTP 调用。
- **开箱即用的模型 Preset（`config.json` `"preset"`）**：
  - 内置 `gemini`、`deepseek`、`minimax`、`kimi`、`openai`、`anthropic`、`ollama` 等 OpenAI/Anthropic 兼容端点模板，只需配置 `key_env`（不写明文密钥）。
  - 自动处理各家模型在 `tool_choice`、`reasoning_effort` / `thinking` 开关、视觉能力降级上的差异。
- **独立 Python 包与 CLI 入口**：支持 `pyproject.toml`（`pipx install` / `uv tool install`），一键生成 `halcyon` 命令与 MCP 配置片段。

### 2. 彻底后台零抢鼠标（Zero-Cursor-Steal Mode）
- **Windows 后台输入通道（`background: true`）**：
  - 对支持消息驱动的窗口（Win32/WPF/Electron/部分引擎窗口）优先走 `PostMessage`（`WM_MOUSEMOVE` / `WM_LBUTTONDOWN` / `WM_LBUTTONUP` / `WM_KEYDOWN` / `WM_KEYUP`），完全不移动物理鼠标指针，也不抢前台焦点。
  - 若目标应用忽略后台消息（画面 `change < 0.5`），自动标注并提示用户是否切换到“前台 + 自动归位光标 + `User Wins`”模式。
- **双模式并发隔离**：只读监控 / 抓帧（`PrintWindow` / DXGI 后台抓屏）与用户鼠标完全并行零冲突；前台动作保持 `User Wins` 即时让权。

### 3. 实时流式与语音协作（Skydive 进阶）
- **自适应低延迟循环**：根据画面变化幅度动态调节抓帧间隔（静止放慢省 token，动画加快跟手）。
- **流式视觉与语音通道**：当 Gemini Live API（`bidiGenerateContent`）或兼容实时视觉模型的账号可用时，可选启用 WebSocket 持续视频帧与 `toolCall` 流式响应，并将语音指令直接映射到 `steer`。

### 4. 安全与版本兼容红线
- 继续保持 `NEVER`（微信/企业微信）、`AntiCheat`（`Fair()`）、密码框/支付确认与 `AQ.`/`AIza`/`sk-` 脱敏规则默认开启。
- 所有新接口（MCP / REST / Python SDK）共用同一套本地 `usage.json` 月度预算账本与 `config.json`。
