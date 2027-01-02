# Privacy Policy — Alcedra

**Effective Version:** `Alcedra v1.0.0-beta`

Alcedra is built on a **local-first, minimum-data** principle. You retain full visibility and control over what stays on your machine and what—if anything—leaves your computer.

## What Leaves Your Computer

| Subsystem / State | Data Processed | Leaves Your Computer? | Storage / Retention |
| :--- | :--- | :--- | :--- |
| **`Idle` (Standby)** | Microphone frames for local Silero VAD + wakeword (`"Hey Alcedra"`) | **No (0 network calls)** | In-memory ring buffer only; **never written to disk**, never uploaded |
| **`Listening` (Local STT)** | Spoken command audio transcribed by local quantized ONNX STT (Sherpa-ONNX / SenseVoice-ONNX) | **No** | Processed locally in RAM; raw audio discarded immediately; model unloaded after idle timeout |
| **Desktop Inspection (`look` / Local OCR)** | Accessibility tree text & local OS OCR | **No** (when used locally or via local MCP/CLI) | Ephemeral in memory |
| **`Guide` Overlay** | Local window coordinates & highlight annotations | **No** | Rendered locally with `WDA_EXCLUDEFROMCAPTURE` |
| **`Thinking` (Planner LLM — Optional)** | Redacted UI text summary (`Mask`-scrubbed) and user instruction | **Only if you configure a cloud LLM** (e.g., Gemini / OpenAI / Anthropic / DeepSeek / `agy`) | Sent over HTTPS to your chosen provider under their API policy; zero telemetry to Alcedra authors |
| **Vision / Video (`watch` / `play` / `--send-picture`)** | Redacted window/video frames (sensitive windows skipped or masked) | **Only when explicitly invoked with a configured vision model** | Not stored by Alcedra; sensitive text painted over before transmission |
| **Local Usage & Config (`~/.alcedra/`)** | Monthly token/cost counters (`usage.json`), local settings (`config.json`), Bearer token (`server.token`) | **No** | Stored locally in `~/.alcedra/`; never transmitted |
| **Update Check (`update`)** | Version tag query to GitHub Releases | Only when update check runs | Public version metadata only; no user or device identifiers |

## Audio Privacy Guarantee
- In **`Idle`** and **`Listening`** states, microphone audio is **never saved to disk** and **never continuously streamed to any cloud server**.
- A physical/global mute hotkey immediately cuts audio ingestion at the daemon boundary.
- Local STT/TTS ONNX models are loaded lazily on demand and automatically released after idle timeout to minimize memory footprint.

## Minimal System & Browser Permissions

| Permission | Scope & Minimal Purpose | Optional? |
| :--- | :--- | :--- |
| **Windows Accessibility / UI Automation** (macOS: Accessibility) | Read UI element labels/states and dispatch deterministic UI actions | Required for desktop automation |
| **Local OCR / Screen Capture** (macOS: Screen Recording) | Fallback text recognition for canvas/custom-drawn windows and visual verification | Optional (skipped for sensitive windows) |
| **Microphone & WASAPI Loopback** | Local wakeword detection, local ONNX STT, and local echo cancellation (AEC) | Optional (only when Voice Daemon is enabled) |
| **Chrome DevTools Protocol (`--cdp`)** | Connects strictly to a single user-specified `127.0.0.1` HTTP(S) tab for DOM inspection/clicking; blocks password/OTP/card inputs | Optional (never enabled on your default browser profile) |
| **Virtual Gamepad (`ViGEmBus`)** | Sends virtual Xbox 360 input to non-anti-cheat games without moving your physical mouse | Optional |

## Zero Telemetry
Alcedra contains **no analytics SDKs, no crash telemetry uploads, no advertising identifiers, and no hidden background beacons**.

## Data Deletion
To remove all local state, delete `~/.alcedra/` (and legacy `~/.halcyon/` if present) and uninstall the plugin/package.
