# Security Policy — Alcedra

**Alcedra** (`v1.0.0-beta`) is designed with a **defense-in-depth, out-of-model safety architecture**. Security boundaries are enforced in local Python/OS code—never solely by LLM prompt instructions.

## Core Security Architecture

### 1. Four-Tier Safety Modes (Default: `Read-Only`)
- **`read_only` (Default startup mode)**: Strictly permits window inspection, accessibility tree reads, OCR, and Q&A. All mouse clicks, keyboard inputs, menu invocations, URL opens, and shell executions are hard-blocked at the local safety gate.
- **`guide`**: Renders non-interactive, click-through screen annotations (`WS_EX_LAYERED | WS_EX_TRANSPARENT`, excluded from screen capture via `WDA_EXCLUDEFROMCAPTURE`) so the user performs every click manually. All automated input remains hard-blocked.
- **`approval`**: Permits low-risk deterministic UI steps while requiring explicit out-of-process human approval before any irreversible or high-risk action.
- **`full_auto`**: Must be explicitly opted into by the user; still subject to physical preemption, `NEVER` app hard blocks, anti-cheat `Fair()` checks, and sensitive window masking.

### 2. Physical Preemption & ≤15 ms Emergency Stop
- On Windows, a local low-level hook (`WH_MOUSE_LL` / `WH_KEYBOARD_LL`) monitors for deliberate physical mouse displacement or a double-tap `Esc` hotkey.
- Triggering physical preemption fires `CancellationToken` within **≤15 ms**, halts automation immediately, and releases any held keyboard keys, mouse buttons, or virtual gamepad states.
- Global emergency stop hotkeys (`Ctrl+Shift+F12` / `Pause`) remain active in all modes.

### 3. Out-of-Process Approval Dialog
- Irreversible or high-risk actions—deleting files, overwriting local documents, sending external messages, payments/purchases, password/OTP entry, or executing terminal commands—are gated by an **independent child process** (`scripts/approval_dialog.py`).
- Because approval is confirmed in an isolated process outside the agent's execution context, an automated agent cannot click its own confirmation button.

### 4. Hard Target Isolation & Sensitive Window Masking
- **Hard-blocked targets (`NEVER`)**: Messaging/communication apps such as WeChat and WeCom are strictly rejected prior to launching or compiling native helpers.
- **Anti-cheat fairness (`Fair()`)**: Protected multiplayer games (e.g., CS2, LoL, Apex Legends) never receive automated input.
- **Sensitive Window Blacklist**: Configurable blacklist covering password managers (1Password, Bitwarden, KeePass, Dashlane, LastPass), banking portals, private/incognito browsers, and credential vaults. When matched, screen capture is skipped or redacted before any processing.

### 5. Local-Only Bridges & Secrets Hygiene
- REST/HTTP MCP bridges bind exclusively to `127.0.0.1` by default and require a random Bearer token stored in `~/.alcedra/server.token`.
- All outbound text and screenshots pass through `Mask` redaction for API keys, bearer tokens, credit cards (Luhn-checked), phone numbers, email addresses, and national IDs.
- Alcedra never logs, prints, or commits API keys (`ALCEDRA_*`, `GEMINI_*`, `OPENAI_*`, etc.).

### 6. MCP First-Class Enforcement
- Every action invoked via `alcedra-mcp` (stdio or HTTP) or the REST bridge passes through the exact same external `SafetyGate` as the CLI and voice daemon—MCP clients cannot bypass `read_only`, `guide`, or out-of-process `approval` gates.

## Reporting a Vulnerability

If you discover a security vulnerability in Alcedra, please **do not** open a public GitHub issue with exploit details. Instead:
1. Use GitHub Security Advisories on the repository (`Security` → `Report a vulnerability`), or
2. Contact the maintainer directly with reproduction steps, affected version (`alcedra --version`), and OS details.

We aim to acknowledge reports within 48 hours and provide a remediation timeline within 7 days.
