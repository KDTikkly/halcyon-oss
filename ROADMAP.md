# Alcedra Roadmap

## Completed

- **`v1.0.0-alpha` (Archive — 原 Halcyon v0.2–v5.4)**
  - Deterministic UI execution plans (`steps` + `verify`/`ensure`/`assert`/`read`)
  - Local Chrome DOM/CDP channel (`alcedra-chrome`)
  - Virtual mouse/keyboard (`PostMessage`) & ViGEmBus Xbox 360 gamepad input
  - Zero-Ollama `agy` adapter and lightweight pilot subagent
- **`v1.0.0-beta` (Current — Alcedra Beta)**
  - Brand rename to **Alcedra** (`alcedra` / `ALCEDRA_*` / `alcedra-desktop` / `alcedra-mcp`) + store compliance (`SECURITY.md`, `PRIVACY.md`)
  - Out-of-model Hard Safety Gates: 4 safety modes (default `read_only`), ≤15 ms Windows physical preemption hook, independent-process approval dialog, sensitive window masking
  - Click-through Guide overlay (`WS_EX_LAYERED | WS_EX_TRANSPARENT` + `WDA_EXCLUDEFROMCAPTURE`)
  - 4-state low-memory resident daemon (`Idle` / `Listening` / `Thinking` / `Executing`), lazy ONNX STT/TTS skeleton, async event bus, WASAPI Loopback AEC hook, hot follow-up window, barge-in, system tray & global mute
  - First-class MCP enforcement + `alcedra --version`, `alcedra doctor [--json]`, `alcedra connect <host>`

## Next (v1.0.0-rc / v1.0.0 GA)

- Native Silero VAD & Sherpa-ONNX / Kokoro model downloader with checksum verification
- Full Windows WASAPI Loopback + WebRTC AEC DSP pipeline
- Chrome Web Store & Antigravity Marketplace packaged releases
- macOS CGEventTap physical preemption & transparent NSWindow Guide overlay parity
