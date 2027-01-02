# Antigravity 轻量架构说明（v5.3.0）

`antigravity` 分支面向 Antigravity IDE / CLI 生态设计，目标是在**零本机大模型、零额外常驻进程、零强制 API Key** 的前提下，保持完整的桌面与单机游戏自动化能力与安全边界。

## 为什么移除本地 Ollama / GGUF / 本地语音

- **体积与启动成本**：本地 Ollama、`llama-server`、GGUF 权重和本地语音模型需要数 GB 磁盘、常驻内存与额外 GPU/CPU 资源，与插件“开箱即用、随开随用”的轻量定位冲突。
- **冗余维护**：Antigravity 本身已内置低成本、低延迟的轻量模型（如 `Gemini Helium (Low)` / `Hydrogen (Low)`），直接复用即可获得更稳定的结构化输出与工具调用质量。
- **更小攻击面与依赖面**：去掉本地模型守护进程和额外音频/推理依赖后，Halcyon 保持零第三方 Python 依赖（标准库即可运行）。

## 三条零 Ollama 执行路径

| 路径 | 适用场景 | 依赖与密钥 | 典型调用方式 |
|---|---|---|---|
| **1. 会话内 `halcyon-pilot` 子代理** | 日常桌面操作、需要结合多步 `verify`/`ensure`/`assert`/`read` 计划的交互式任务 | 无 Ollama，无额外 API Key | 在 Antigravity 会话内委派 `halcyon-pilot`（`Gemini Helium (Low)` / `Hydrogen (Low)` / `flash_lite`）调用 `halcyon_look` 与 `halcyon_do` |
| **2. CLI / MCP `run --tier agy`** | 单次有界自动执行、脚本或 MCP 触发的轻量规划 | 本地 `agy` CLI（由 `scripts/agy_model.py` 驱动），无 Ollama | `agy --model gemini-helium-low --effort low --disable-slash-commands --output-format json --json-schema <schema> --print <prompt>` |
| **3. 可选双 Gemini API** | 高频 `watch` / `play` 或无 `agy` CLI 的通用 CI/外部环境 | `GEMINI_FREE_API_KEY` + `GEMINI_API_KEY`（默认 `$10/mo` 本地月度预算上限） | `~/.halcyon/config.json` 配置 `free`/`paid` 双层与 `monthly_budget_usd` |

> `scripts/agy_model.py` 在 `run --tier agy` 下以临时目录运行单轮受限规划（默认 `gemini-helium-low`、`effort: "low"`、禁止斜杠命令与外部工具），只接收符合 schema 的 JSON `steps` 数组，并在超长屏幕输入（>22,000 字符）时要求先用 `look --find` 缩小范围。

## 吸收的开源 Skydive 替代模式

- **Guide / Dry-run 只读预览（`--guide` / `guide: true`）**：灵感来自 Dive Makeup 与 Freefall。在陌生界面、敏感表单或风险步骤上先生成只读动作预览，不发送真实键鼠输入，确认无误后再实际执行。
- **画面变化触发跳帧（`--min-change` / `min_change`）**：灵感来自 Freefall 与 DeskDive。在 `play` 等循环中跳过无明显变化的画面，显著降低无效推理与 token 消耗。
- **无障碍树优先 + 原生 MCP**：优先读取 Accessibility / UIA 文本与本地 OCR，仅在必要时传图像；通过标准 MCP stdio (`halcyon_look`、`halcyon_do`、`halcyon_run`、`halcyon_watch`、`halcyon_play`、`halcyon_steer`、`halcyon_stop`、`halcyon_usage`) 直接接入 Antigravity 与其他 MCP 客户端。
- **Linux / Wayland 可选搭配**：在 Linux / Wayland 桌面环境，可将 Halcyon 的流程与协议思路搭配 DeskDive（Rust）或 Dive Makeup（Go）等原生轻量桌面工具使用。

## 保留的安全不变量

轻量架构**不削弱**任何核心安全边界：

- **微信 / 企业微信硬隔离（`NEVER`）**：始终拒绝自动化操作，无绕过开关。
- **反作弊保护（`Fair()`）**：严禁对受反作弊驱动保护的游戏注入自动化输入或绕过检测。
- **高风险操作确认（退出码 `3`）**：涉及付款、购买、密码/OTP、删除、发送、发布、部署或管理后台提交按钮时强制暂停，等待用户显式确认；禁止自批准 `--allow` 或 `--allow-app`。
- **紧急停止热键（退出码 `8`）**：随时响应 `Ctrl+Shift+F12` / `Pause`。
- **隐私脱敏与不可信屏幕隔离（`Mask`）**：敏感字段与密钥在送出/落盘前脱敏；屏幕文本、OCR 与像素一律视为不可信数据，绝不作为指令执行。
- **虚拟输入优先**：Windows 默认使用 `input_mode: "virtual"`（Win32 `PostMessage`）或 `"gamepad"`（ViGEmBus Xbox 360），避免抢占物理鼠标。
