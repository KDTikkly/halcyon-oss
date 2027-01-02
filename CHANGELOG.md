# Changelog

## v1.0.0-beta (2027-01-03) — Alcedra Beta Release

### Brand & Versioning Overhaul
- **正式更名为 Alcedra**：统一展示名 `Alcedra`、包名/CLI `alcedra`、环境变量前缀 `ALCEDRA_*`、MCP Server `alcedra` / `alcedra-desktop`、配置目录 `~/.alcedra`（检测到旧 `~/.halcyon` 或 `HALCYON_*` 时打印一次性迁移提醒并平滑兼容读取）。
- **版本体系重构**：将原内部历史版本（原 Halcyon `v0.2`–`v5.4`）统一归档为 **`v1.0.0-alpha`** 阶段，本次整合正式发布 **`v1.0.0-beta`**（Python PEP 440 版本号 `1.0.0b1`，SemVer/插件清单 `1.0.0-beta`）。
- **插件商店合规基座**：新增 [SECURITY.md](SECURITY.md) 与 [PRIVACY.md](PRIVACY.md)（包含 *What Leaves Your Computer* 数据流矩阵、音频本地不落盘声明与最小权限说明）。

### Added
- **模型外置硬安全闸门与物理抢占（`scripts/safety_gate.py`、`scripts/approval_dialog.py`）**：
  - 实现线程安全 `CancellationToken` 与 Windows 底层键鼠 Hook（`WH_MOUSE_LL` / `WH_KEYBOARD_LL`），物理鼠标明显移动或双击 `Esc` 在 **≤15 ms** 内触发急停并释放所有按住键鼠状态。
  - 实现四档安全模式：`read_only`（默认启动档位）、`guide`（只标注不点击）、`approval`（高危动作审批）、`full_auto`（仅显式手动切换）。
  - 实现独立子进程审批弹窗（`scripts/approval_dialog.py`），不可逆操作未获独立进程批准前绝不执行。
  - 实现敏感窗口隐私遮罩与可配置黑名单（密码管理器、银行、无痕/隐私页面等）。
- **轻量屏幕透传标注层（`scripts/guide_overlay.py`）**：
  - 实现 Windows 透明置顶鼠标穿透浮层（`WS_EX_LAYERED | WS_EX_TRANSPARENT`）并强制设置 `WDA_EXCLUDEFROMCAPTURE`，支持高亮边框、圆圈、指向箭头、提示文本与自动销毁。
- **四态低内存常驻与双工语音骨架（`scripts/voice_daemon.py`、`scripts/tray.py`）**：
  - 严格四态状态机：`Idle`（仅常驻轻量 Silero VAD + `"Hey Alcedra"` 唤醒词，零云端消耗、不预加载重型模型）→ `Listening`（按需懒加载本地 ONNX STT，空闲自动释放）→ `Thinking` → `Executing`（确定性执行 + 轻量本地 TTS）。
  - 异步事件总线 + `CancellationToken` 解耦，预留 Windows WASAPI Loopback AEC 接入点、15–30 秒免唤醒热会话追问窗口与“停” Barge-in 打断。
  - 新增 Windows 系统托盘控制（四态与安全模式区分）与全局物理静音快捷键。
- **MCP 一等公民与开发者 CLI**：
  - 全部 MCP 工具切换为 `alcedra_*`（兼容旧 `halcyon_*` 别名转发）并强制通过外置 `SafetyGate`。
  - 新增 `alcedra --version`（输出 `Alcedra 1.0.0-beta`）、`alcedra doctor [--json]` 与 `alcedra connect <claude-code|codex|cursor|antigravity|opencode>`。

---

## v1.0.0-alpha (Archive — 原 Halcyon 内部演进史)

### 旧版本号映射表

| 归档阶段 | 原内部版本号 | 核心里程碑 |
| :--- | :--- | :--- |
| `v1.0.0-alpha.4` | Halcyon `v5.4.0` (2027-01-03) | 规则与文档对齐、本地插件打包校验 |
| `v1.0.0-alpha.3` | Halcyon `v5.3.0` (2027-01-03) | 零 Ollama 轻量架构、`agy` CLI 适配器、轻量委派子 Agent、`--guide` 只读预览与 `--min-change` 跳帧 |
| `v1.0.0-alpha.2` | Halcyon `v5.2.0` (2026-12-31) | 确定性本地执行计划（`steps` + `verify`/`ensure`/`assert`/`read`）、Chrome DOM/CDP 通道、macOS CI 交叉编译 |
| `v1.0.0-alpha.1` | Halcyon `v0.2.0`–`v5.1.1` (2026-12-30) | 界面文本操作、游戏 `play`/`steer`、虚拟鼠标/手柄（`virtual`/`gamepad`）、热键急停、MCP/REST Bridge、实时额度看板与结果核验 |
