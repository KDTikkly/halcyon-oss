# Alcedra 架构说明（v1.0.0-beta）

Alcedra `v1.0.0-beta` 在保留 `v1.0.0-alpha`（原 Halcyon `v5.2–v5.4`）确定性执行引擎与零 Ollama 轻量路由的基础上，新增四大核心子系统：

1. **外置硬安全闸门（`scripts/safety_gate.py` + `scripts/approval_dialog.py`）**
   - `SafetyMode`：`read_only`（默认） / `guide` / `approval` / `full_auto`
   - `CancellationToken` + `PhysicalPreemptMonitor`（Windows `WH_MOUSE_LL` / `WH_KEYBOARD_LL`，≤15 ms 急停并释放所有按住键鼠）
   - `ApprovalProcessGate`（独立子进程弹窗确认不可逆高危操作）
   - `SensitiveWindowMasker`（敏感窗口黑名单命中时跳过截屏或打码）
2. **轻量屏幕透传标注层（`scripts/guide_overlay.py`）**
   - Windows `WS_EX_LAYERED | WS_EX_TRANSPARENT` 透明置顶鼠标穿透浮层
   - 强制调用 `SetWindowDisplayAffinity(..., WDA_EXCLUDEFROMCAPTURE)`，对截屏不可见
3. **四态低内存常驻与双工语音骨架（`scripts/voice_daemon.py` + `scripts/tray.py`）**
   - `Idle`（仅 Silero VAD + `"Hey Alcedra"` 唤醒词，零云端调用、不加载重型 STT/TTS）
   - `Listening`（懒加载本地 ONNX 量化 STT，空闲自动释放）
   - `Thinking`（按需调用 Planner）
   - `Executing`（确定性执行 + 轻量本地 TTS）
   - `AsyncEventBus` + `WasapiLoopbackAEC` 接入点 + 15–30s 免唤醒热会话窗口 + “停” Barge-in + Windows 托盘与全局物理静音
4. **MCP 一等公民与开发者 CLI**
   - 全部 MCP 工具（`alcedra_*`）统一受 `SafetyGate` 管控
   - `alcedra --version`、`alcedra doctor [--json]`、`alcedra connect <claude-code|codex|cursor|antigravity|opencode>`
