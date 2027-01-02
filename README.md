<p align="center">
  <img src="assets/logo.png" width="128" height="128" alt="Alcedra mascot avatar" />
</p>

# Alcedra · v1.0.0-beta

本地优先的跨平台桌面与 Chrome DOM 自动化引擎（原 Halcyon 归档为 `v1.0.0-alpha`，本次正式更名为 **Alcedra** 并发布 **`v1.0.0-beta`**）。

## 核心特性（v1.0.0-beta）

1. **模型外置硬安全闸门与物理抢占（Hard Safety Gates）**
   - **默认 `Read-Only` 启动**：四档安全模式（`read_only` / `guide` / `approval` / `full_auto`），安全策略由本地 Python/OS 守护强制执行，不依赖 Prompt 约束。
   - **≤15 ms 物理抢占急停**：Windows 底层键鼠 Hook 监听物理鼠标明显位移或双击 `Esc`，瞬间触发 `CancellationToken` 并释放所有按住的键鼠状态。
   - **独立进程审批弹窗**：删除文件、覆盖文档、外发消息、支付、密码/OTP 或终端命令由独立子进程弹窗确认（Agent 无法自点确认按钮）。
   - **敏感窗口隐私遮罩**：命中密码管理器、银行、无痕/隐私页面黑名单时自动跳过采集或打码。
2. **轻量屏幕透传标注层（Guide 模式）**
   - Windows 透明置顶鼠标穿透浮层（`WS_EX_LAYERED | WS_EX_TRANSPARENT`），强制启用 `WDA_EXCLUDEFROMCAPTURE`（对截屏不可见，不污染视觉感知）。
   - 支持高亮边框、圆圈、指向箭头与简短提示文本，实现“AI 指明位置 + 用户自己点击”。
3. **四态低内存常驻与双工语音骨架**
   - `Idle`（仅 Silero VAD + `"Hey Alcedra"` 唤醒词，零云端消耗）→ `Listening`（懒加载 ONNX 量化 STT，空闲自动释放）→ `Thinking` → `Executing`（确定性执行 + 轻量本地 TTS）。
   - 异步事件总线 + `CancellationToken` + WASAPI Loopback AEC 接入点 + 15–30 秒免唤醒热会话窗口 + “停” Barge-in 打断 + 系统托盘与全局物理静音。
4. **MCP 一等公民与一键桥接 CLI**
   - 完整 `alcedra-mcp`（stdio / HTTP）与本地 `127.0.0.1` REST Bridge，全部工具统一过外置 `SafetyGate`。
   - 开箱即用开发者 CLI：`alcedra --version`、`alcedra doctor [--json]`、`alcedra connect <claude-code|codex|cursor|antigravity|opencode>`。
5. **保留 `alpha` 全部核心护城河**
   - 确定性本地执行计划（`steps` + `verify` / `ensure` / `assert` / `read`）、Chrome DOM/CDP 通道、虚拟外设（`virtual` / `gamepad`）、零 Ollama `agy` 适配器与 `alcedra-pilot` 子 Agent。

## 快速开始

### 安装 Python 包与 CLI

```powershell
pip install .
alcedra --version
alcedra doctor
```

### 一键桥接主流编程 Agent（MCP）

```powershell
alcedra connect antigravity
alcedra connect claude-code
alcedra connect codex
alcedra connect cursor
alcedra connect opencode
```

### 作为 Antigravity Plugin 安装

```powershell
New-Item -ItemType Directory -Force "$HOME\.gemini\config\plugins\alcedra" | Out-Null
# 将本仓库插件文件复制到 "$HOME\.gemini\config\plugins\alcedra" 后运行：
py -3 "$HOME\.gemini\config\plugins\alcedra\scripts\alcedra.py" setup
```

### 从旧版 Halcyon 平滑迁移

Alcedra 默认使用 `~/.alcedra` 目录与 `ALCEDRA_*` 环境变量。若本机仍存在旧 `~/.halcyon` 配置目录或 `HALCYON_*` 环境变量，Alcedra 会在首次运行时打印一次性迁移提醒并自动兼容读取。

## 版本演进（alpha → v1.0.0-beta）

| 版本 | 阶段 | 说明 |
| :--- | :--- | :--- |
| **`v1.0.0-beta`**（Python `1.0.0b1`） | **Beta（当前）** | 品牌正式更名为 **Alcedra**；外置硬安全闸门、Guide 透传浮层、四态语音骨架与托盘、`doctor`/`connect` CLI、`SECURITY.md`/`PRIVACY.md` |
| `v1.0.0-alpha`（原 Halcyon `v5.2`–`v5.4`） | Alpha（已归档） | 确定性执行计划与自动核验、Chrome DOM/CDP、零 Ollama `agy` 与子 Agent、游戏 `play`/`steer`、虚拟键鼠/手柄与实时额度看板 |

完整演进记录见 [CHANGELOG.md](CHANGELOG.md)。

## 安全与隐私

- 安全架构与漏洞披露见 [SECURITY.md](SECURITY.md)
- 数据流矩阵（*What Leaves Your Computer*）与最小权限说明见 [PRIVACY.md](PRIVACY.md)
