# Changelog

## v5.4.0 (2027-01-03)

### Changed
- 更新规则与文档说明（`rules/AGENTS.md`、`agents/halcyon-pilot.md`、`SKILL.md`、`README.md`、`ROADMAP.md`、`references/antigravity-architecture.md`），同步版本号至 `5.4.0` 并重新安装本地 Antigravity 插件包。

## v5.3.0 (2027-01-03) — Antigravity Edition

### Added & Changed
- **独立 `antigravity` 分支（零 Ollama / 零本地大模型与语音依赖）**：保留 `main` 分支不动，专为 Google Antigravity 打造超轻量分支，彻底移除 Ollama、本地 Qwen、GGUF 与本地语音依赖。
- **内置轻量委派子 Agent（`agents/halcyon-pilot.md`）**：面向 `Gemini Helium (Low)` / `Gemini Hydrogen (Low)` 调优，仅用 `halcyon_look` + `halcyon_do` 即可实现零 Ollama、零额外 API Key 的多步桌面操作。
- **零依赖 `agy` CLI 模型适配器（`scripts/agy_model.py`）**：新增 `--tier agy`（默认 `gemini-helium-low` + `--effort low` + `--json-schema`），与现有双 Gemini API（免费层 `free` + `$10/月` 付费兜底 `paid`）共存；`--tier auto` 自动在双 API 与零配置 `agy` 间路由。
- **吸收 Skydive 开源替代生态模式**：
  - 新增 **`--guide` / `guide: true` 只读引导预览**（灵感来自 Dive Makeup / Freefall）：只读取界面并规划列出步骤，绝不真正点击或输入。
  - 新增 **`--min-change` / `min_change` 变化触发跳帧**（灵感来自 Freefall / DeskDive）：在 `play` 模式下画面变化低于阈值时跳过重复模型调用，节省配额。
- **配置模板与测试更新**：从 `PRESETS` 与 `init-config` 中移除 `ollama`，新增 `agy` 与 `antigravity_dual` 模板；新增 `tests/test_antigravity.py` 并纳入 CI。
- **安全护栏保持完整**：微信/企业微信 `NEVER` 硬拦截、退出码 `3` 高风险确认与 `Mask` 隐私脱敏均原样保留。

## v5.2.0 (2026-12-31)

- 新增本地执行计划。CLI、MCP 和 REST 支持按目标状态操作、跳过已完成步骤、回读控件并核验最终结果。
- 新增可选 Chrome DOM/CDP 通道，使用 Node.js 22+ 连接指定的本机标签页。
- 更新架构图和使用说明。普通分支推送在 Intel Mac 上运行测试，同时交叉编译 Apple Silicon 版本。可通过手动工作流在 Apple Silicon 上原生运行。版本标签不重复触发分支测试。

## v5.1.1 (2026-12-30)

- 桌面操作增加结果核验。HTTP(S) 链接可核对目标地址，`press` 和 `url` 可指定 `expect` 检查新的界面内容。
- 识别相邻的同名行和链接，支持用 `href` 区分不同目标。无法确定时停止并请求更精确的定位信息。
- 在自主模式下抑制同一批次或界面未变时的连续重复按钮和链接操作。手动 `do` 仍可按调用方要求重复执行。
- 关闭并发竞速且后续还有免费模型时，桌面纯文本请求的免费模型超时从 30 秒缩短到 10 秒。最后一个免费模型保留 30 秒，图片请求保持 90 秒。

## v0.5.1 (2026-12-30)

### Added & Changed
- **默认纯虚拟外设输入（绝不抢物理鼠标）**：
  - `play` 在 Windows 上默认启用 **`input_mode: "virtual"`**（Win32 `PostMessage` 虚拟鼠标/键盘 + `PrintWindow` 抓帧），彻底不移动用户物理光标、不抢前台焦点；需物理 `SendInput` 时显式传 `--input physical`。
  - 新增可选 **ViGEmBus 虚拟 Xbox 360 手柄通道（`--gamepad` / `--input gamepad`）**：支持 `pad_btn`、`pad_stick`、`pad_trigger`，零依赖懒加载可选 `vgamepad`，并在每次输出前强制调用 `op="fair"` 执行微信。
- **放宽停止条件（默认 `stop_policy: "hotkey"`）**：
  - 正常移动鼠标、打字或游戏内 `Esc` 不再误触发 `User Wins` 中断；仅在主动按下 **`Ctrl+Shift+F12`**、**`Pause`** 或调用 `halcyon stop` 时停止并释放按键/摇杆。支持 `--stop-policy strict` 切回旧版严格让权。
- **内置实时额度看板（`halcyon.py dashboard`）**：
  - 启动 `http://127.0.0.1:18429/` 实时网页看板（每 2 秒自动刷新，零密钥，浅色/深色自适应）。

## v0.5.0 (2026-12-30)

### Added & Changed
- **Antigravity Plugin 打包与二次元翠鸟 Logo（上架就绪）**：
  - 新增规范 `plugin.json`（含官方 `$schema`）、`assets/logo.png`（512×512 透明底二次元翠鸟徽标，适配浅色/深色主题）、`mcp_config.json`、`scripts/mcp-launcher.mjs`（跨平台零依赖 Node 启动器）、`rules/AGENTS.md`（常驻安全护栏）与 `skills/halcyon/SKILL.md`。
- **通用标准接口（适配任意模型与 Agent Harness）**：
  - 新增零依赖 **MCP Server**（`halcyon.py mcp [--transport stdio|http]`），暴露 `halcyon_look`、`halcyon_do`、`halcyon_run`、`halcyon_play`、`halcyon_watch`、`halcyon_steer`、`halcyon_usage`、`halcyon_stop`。
  - 新增仅绑定 `127.0.0.1` 的 **OpenAI-Compatible REST Bridge**（`halcyon.py serve --port 18421`，Bearer token 存 `~/.halcyon/server.token`），提供 `/health`、`/v1/tools`、`/v1/execute`、`/v1/frame`、`/v1/usage`、`/v1/steer`、`/v1/stop`、`/mcp`。
  - 新增 8 家内置模型 **Preset**（`gemini`、`deepseek`、`minimax`、`kimi`、`qwen`、`openai`、`anthropic`、`ollama`）、价格表扩展、`tool_choice` 字符串兼容修复与 `halcyon.py init-config`。
  - 新增 `pyproject.toml` 与 `scripts/__init__.py`，支持标准 Python 包安装（`halcyon` CLI 命令）。
- **Windows 后台零抢鼠标模式（`--background`）**：
  - `HalcyonWin.cs` 新增 Win32 `PostMessage` 后台点击、拖拽、移动、单键与持续按键通道，以及纯 `PrintWindow` 非抢焦点抓帧（保留 `Guard()`、`Fair()` 反作弊与 `Esc` 让权）。
  - `Player.play()` 在后台模式下不再因用户移动鼠标而退出，并增加连续 2 轮 `change < 0.5` 自动降级提示与自适应抓帧间隔。
- **测试与 CI**：新增 `tests/test_universal.py`（覆盖 Preset、MCP JSON-RPC、REST Bridge、后台模式与 Plugin 规范校验），并加入 Windows / macOS 双端 CI。

## v0.4.0 (2026-12-30)

### Added & Changed
- **Skydive 策略对齐（游戏模式 + 拦截策略）**：
  - **User Wins 即时让权（退出码 `8`）**：Windows 助手 `HalcyonWin.cs` 新增 `GetAsyncKeyState(VK_ESCAPE)`、物理鼠标位移检测与 `user_active` 协议；用户动鼠标、按键或按 `Esc` 立刻释放所有按住的按键/鼠标并暂停。
  - **双帧视觉对比与青色操作标记**：`frame` 新增 `mark` 叠加（青色十字/拖拽轨迹），`Player.play()` 每轮发送上一帧 + 当前帧、记录精确坐标动作日志，并在画面几乎无变化时给出纠偏提示。
  - **运行中实时引导**：新增 `halcyon.py steer "新指示"`（`steer.jsonl`），可在游戏运行中途动态改向。
  - **动作级拦截策略**：默认 `"policy": "skydive"`（聚焦高风险动作停下确认，保留 `WeChat`），支持在 `config.json` 切换 `"policy": "strict"`。
- **合并修复新版 `AQ.` Gemini API Key 与 Windows 环境变量回退读取**（含 `AQ\.[\w.-]{30,}` 隐私脱敏正则）。

## v0.3.2 (2026-12-30)

### Fixed
- **新版 `AQ.` Gemini API Key 与 Windows 环境变量回退读取**：新增 `env_key()` 自动去除首尾空白/引号、过滤残留控制字符（如粘贴失败留下的 `0x16`），并在 Windows 上当进程环境变量缺失/过短/含控制字符时自动回退读取最新用户/系统注册表环境变量（无需重启宿主即可恢复）。
- **隐私脱敏补全**：`PRIVATE` 密钥脱敏正则新增 `AQ\.[\w.-]{30,}` 规则，覆盖新版 Google AI Studio 密钥格式。

## v0.3.1 (2026-12-30)

### Added
- **强制更新弹窗与退出码 `4`**：默认启用 `require_latest: true`，检测到 `KDTikkly/halcyon-oss` GitHub Releases 有新版本时弹出系统置顶对话框（Windows `MessageBoxW` / macOS `osascript`）供用户点击「立即更新」或「退出」；拒绝、关闭或无界面环境下自动以退出码 `4`（`UPDATE_REQUIRED`）停止运行。
- **`SKILL.md` 对话内更新卡片规范**：当命令返回退出码 `4` 时，在对话内渲染紧凑更新卡片引导用户更新。
- 支持 `"require_latest": false` 开发者暂缓普通版本拦截（仍受 `min_version` 约束），并扩展 `tests/test_game.py` 覆盖弹窗同意/拒绝/暂缓分支。

## v0.3.0 (2026-12-30)

### Added
- **游戏模式（`play`）**：
  - Windows 助手 [HalcyonWin.cs](scripts/win/HalcyonWin.cs) 新增快速抓屏 `frame`（前景优先 `CopyFromScreen` 并叠加 `0..1000` 坐标网格）、`click_xy`、`drag`（平滑插值拖拽）、`move`、`move_rel`（相对鼠标移动）、`hold`（硬件扫描码 `KEYEVENTF_SCANCODE` 持续按键，异常自动释放）及可选 `key.scan`。
  - 支持扫描用户与公共桌面 `.lnk` 快捷方式以启动未写入 `App Paths` 的启动器与游戏。
  - `scripts/halcyon.py` 新增 `Player` 循环、`GAME_SYSTEM`/`GAME_TOOL` 与 `play` 子命令，默认纳入 `paid_modes`（支持 `--tier free` 免费测试）。
- **检查更新与可选强制/自动更新（`update`）**：
  - 新增 `halcyon.py update [--check] [--force]`，从 `KDTikkly/halcyon-oss` GitHub Releases 拉取更新包原地升级技能文件（保留本地 `config.json` 与 `usage.json`）。
  - 支持每 24 小时后台版本检测、`"auto_update": true` 自动更新及 Release 说明中的 `min_version` 最低版本要求。
- **测试与 CI**：新增 `tests/test_game.py`（加入 Windows / macOS 双端 CI）与 Windows 画布小游戏 `tests/GameApp.cs`。

## v0.2.0 (2026-12-30)

### Added
- **双 Key 智能路由**：支持在 `~/.halcyon/config.json` 中同时配置 `free` 与 `paid` 层级（或直接设置 `GEMINI_FREE_API_KEY` + `GEMINI_API_KEY` 自动分流），并新增 `--tier auto|free|paid` 参数；日常 `run` 优先免费层、遇 `429`/失败自动切换付费层（冷却 60 秒），`watch` 与 `--send-picture` 默认走付费层，支持 `hedge: false` 关闭并发竞速且禁止从免费层跨层竞速到付费层。
- **本地月度美元预算上限**：支持 `monthly_budget_usd` 与自定义 `prices`，按月原子写入 `~/.halcyon/usage.json`（只保存 token 与预估美元，不保存界面文字或密钥，跨月自动清零），超额时在发请求前拦截付费调用（退出码 `2`）。
- **额度查询与对话内面板**：新增 `halcyon.py usage [--json]` 子命令、`--version` 标志，并更新 `SKILL.md` 以支持 `/halcyon` / `--halcyon` 内联额度消耗面板。
- **路由单元测试与 CI**：新增 `tests/test_routing.py` 并加入 GitHub Actions Windows / macOS 测试流程。
- **`.gitignore`**：忽略 Python 缓存、本地 `config.json` / `usage.json` / 运行态文件及构建产物。

### Changed
- 清理 `scripts/halcyon.py` 与 `tests/test_rules.py` 中的具体商业/业务词，统一替换为通用风控与后台菜单示例。
- 更新 `README.md` 与 `references/models.md`，补充双 Key 路由、预算上限与 Windows 实测记录。
