#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Out-of-model Hard Safety Gates, physical preemption hook, and privacy masking for Alcedra."""
import ctypes
import ctypes.wintypes as wintypes
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, List, Optional, Sequence, Tuple

WIN = sys.platform == "win32"
HERE = os.path.dirname(os.path.abspath(__file__))

# Win32 low-level hook constants
WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14
WM_KEYDOWN = 0x0100
WM_SYSKEYDOWN = 0x0104
WM_MOUSEMOVE = 0x0200
WM_QUIT = 0x0012
VK_ESCAPE = 0x1B
LLMHF_INJECTED = 0x00000001
LLKHF_INJECTED = 0x00000010
KEYEVENTF_KEYUP = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEUP = 0x0040

NEVER_APPS_RE = re.compile(
    r"wechat|weixin|wecom|wxwork|微信|企业微信|tencent\s+micro\s+messenger",
    re.I,
)

DEFAULT_SENSITIVE_PATTERNS = (
    r"1password",
    r"bitwarden",
    r"keepass",
    r"lastpass",
    r"dashlane",
    r"proton\s*pass",
    r"enpass",
    r"keychain|钥匙串",
    r"credential\s*manager|凭据管理器",
    r"inprivate|incognito|无痕|隐私浏览|private\s+browsing",
    r"\bbank\b|网银|网上银行|中国银行|工商银行|建设银行|农业银行|招商银行|alipay|支付宝|paypal|stripe\s+dashboard",
    r"metamask|ledger\s+live|trezor|seed\s+phrase|助记词",
)

READ_ONLY_OPS = frozenset({
    "look", "see", "read", "assert", "find", "usage", "doctor", "setup",
    "guide", "highlight", "wait", "done", "ask", "status", "ping",
})

MUTATING_OPS = frozenset({
    "press", "set", "type", "menu", "key", "scroll", "open", "url", "ensure",
    "click_xy", "drag", "move", "move_rel", "hold", "pad_btn", "pad_stick",
    "pad_trigger", "delete", "overwrite", "send", "pay", "shell", "exec",
    "run_command", "write_file",
})

HIGH_RISK_RULES: Tuple[Tuple[str, re.Pattern], ...] = (
    ("delete_file", re.compile(r"\b(delete|remove|erase|purge|rmdir|unlink|rm\s+-|del\s+/|format\s+disk|trash)\b|删除|清空回收站|永久删除|移除", re.I)),
    ("overwrite_doc", re.compile(r"\b(overwrite|replace\s+file|truncate|save\s+over)\b|覆盖|替换文件|覆写", re.I)),
    ("external_send", re.compile(r"\b(send|publish|post|broadcast|tweet|reply\s+all|submit\s+message|email\s+send)\b|发送|外发|发布|群发|提交评论", re.I)),
    ("payment", re.compile(r"\b(pay|payment|purchase|buy\s+now|checkout|place\s+order|wire\s+transfer|confirm\s+order)\b|付款|支付|立即购买|确认订单|转账|下单|结算", re.I)),
    ("terminal_exec", re.compile(r"\b(shell|powershell|cmd\.exe|bash|sh\s+-c|exec|run_command|terminal|sudo)\b|执行命令|运行终端", re.I)),
    ("credential", re.compile(r"\b(password|passcode|otp|one[- ]time|2fa|verification\s+code|secret\s+key|api\s*key)\b|密码|验证码|口令", re.I)),
)


class SafetyMode(str, Enum):
    """Four-tier out-of-model safety modes (default startup: READ_ONLY)."""

    READ_ONLY = "read_only"
    GUIDE = "guide"
    APPROVAL = "approval"
    FULL_AUTO = "full_auto"

    @classmethod
    def parse(cls, value: Optional[str], default: "SafetyMode" = None) -> "SafetyMode":
        fallback = default if default is not None else cls.READ_ONLY
        if isinstance(value, cls):
            return value
        norm = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
        aliases = {
            "readonly": cls.READ_ONLY,
            "read_only": cls.READ_ONLY,
            "guide": cls.GUIDE,
            "approval": cls.APPROVAL,
            "full_auto": cls.FULL_AUTO,
            "fullauto": cls.FULL_AUTO,
        }
        return aliases.get(norm, fallback)


class CancellationToken:
    """Thread-safe cancellation token with sub-millisecond preemption latency tracking."""

    def __init__(self):
        self._lock = threading.Lock()
        self._event = threading.Event()
        self._callbacks: List[Callable[[], None]] = []
        self.reason: str = ""
        self.triggered_at_ns: Optional[int] = None
        self.latency_ms: Optional[float] = None

    @property
    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def register_release_callback(self, callback: Callable[[], None]) -> None:
        with self._lock:
            self._callbacks.append(callback)

    def cancel(self, reason: str = "cancelled", event_ts_ns: Optional[int] = None) -> float:
        """Trigger cancellation immediately and run all input-release callbacks."""
        now_ns = time.perf_counter_ns()
        start_ns = event_ts_ns if event_ts_ns is not None else now_ns
        with self._lock:
            already = self._event.is_set()
            if not already:
                self.reason = reason
                self._event.set()
            callbacks = list(self._callbacks)
        for cb in callbacks:
            try:
                cb()
            except Exception:
                pass
        done_ns = time.perf_counter_ns()
        latency = (done_ns - start_ns) / 1_000_000.0
        with self._lock:
            if not already:
                self.triggered_at_ns = done_ns
                self.latency_ms = latency
        return latency

    def reset(self) -> None:
        with self._lock:
            self._event.clear()
            self.reason = ""
            self.triggered_at_ns = None
            self.latency_ms = None


class InputStateTracker:
    """Tracks any held keyboard keys or mouse buttons and zeroes them on preemption."""

    def __init__(self, send_os_release: bool = False):
        self._lock = threading.Lock()
        self.held_keys: set = set()
        self.held_buttons: set = set()
        self.send_os_release = send_os_release and WIN
        self.release_count: int = 0

    def key_down(self, key: str) -> None:
        with self._lock:
            self.held_keys.add(str(key))

    def key_up(self, key: str) -> None:
        with self._lock:
            self.held_keys.discard(str(key))

    def button_down(self, button: str) -> None:
        with self._lock:
            self.held_buttons.add(str(button).lower())

    def button_up(self, button: str) -> None:
        with self._lock:
            self.held_buttons.discard(str(button).lower())

    def snapshot(self) -> Dict[str, List[str]]:
        with self._lock:
            return {
                "keys": sorted(self.held_keys),
                "buttons": sorted(self.held_buttons),
            }

    def release_all(self) -> None:
        with self._lock:
            keys = list(self.held_keys)
            buttons = list(self.held_buttons)
            self.held_keys.clear()
            self.held_buttons.clear()
            self.release_count += 1
        if self.send_os_release and WIN:
            user32 = ctypes.windll.user32
            for btn in buttons:
                flag = {
                    "left": MOUSEEVENTF_LEFTUP,
                    "right": MOUSEEVENTF_RIGHTUP,
                    "middle": MOUSEEVENTF_MIDDLEUP,
                }.get(btn)
                if flag:
                    try:
                        user32.mouse_event(flag, 0, 0, 0, 0)
                    except Exception:
                        pass
            for k in keys:
                if isinstance(k, int) or (isinstance(k, str) and k.isdigit()):
                    try:
                        user32.keybd_event(int(k), 0, KEYEVENTF_KEYUP, 0)
                    except Exception:
                        pass


class PhysicalPreemptMonitor:
    """Windows low-level hook + testable event processor for physical mouse & double-Esc preemption."""

    def __init__(
        self,
        token: CancellationToken,
        mouse_threshold_px: float = 24.0,
        esc_window_ms: float = 450.0,
    ):
        self.token = token
        self.mouse_threshold_px = float(mouse_threshold_px)
        self.esc_window_ms = float(esc_window_ms)
        self._last_pos: Optional[Tuple[int, int]] = None
        self._last_esc_ns: Optional[int] = None
        self._thread: Optional[threading.Thread] = None
        self._thread_id: int = 0
        self._running = False
        self._hooks: List[int] = []

    def reset_tracking(self) -> None:
        self._last_pos = None
        self._last_esc_ns = None

    def on_mouse_move(
        self,
        x: int,
        y: int,
        injected: bool = False,
        ts_ns: Optional[int] = None,
    ) -> bool:
        """Process a mouse movement; returns True if physical preemption fired."""
        if injected or self.token.is_cancelled:
            return False
        event_ts = ts_ns if ts_ns is not None else time.perf_counter_ns()
        if self._last_pos is None:
            self._last_pos = (int(x), int(y))
            return False
        dx = int(x) - self._last_pos[0]
        dy = int(y) - self._last_pos[1]
        dist = math.hypot(dx, dy)
        if dist >= self.mouse_threshold_px:
            self.token.cancel(
                reason=f"physical_mouse_preempt ({dist:.1f}px)",
                event_ts_ns=event_ts,
            )
            return True
        return False

    def on_key_down(
        self,
        vk_code: int,
        injected: bool = False,
        ts_ns: Optional[int] = None,
    ) -> bool:
        """Process a keydown event; returns True if double-tap Esc preemption fired."""
        if injected or self.token.is_cancelled:
            return False
        if int(vk_code) != VK_ESCAPE:
            return False
        event_ts = ts_ns if ts_ns is not None else time.perf_counter_ns()
        if self._last_esc_ns is not None:
            delta_ms = (event_ts - self._last_esc_ns) / 1_000_000.0
            if 0 <= delta_ms <= self.esc_window_ms:
                self._last_esc_ns = None
                self.token.cancel(
                    reason=f"double_esc_preempt ({delta_ms:.1f}ms)",
                    event_ts_ns=event_ts,
                )
                return True
        self._last_esc_ns = event_ts
        return False

    def start(self) -> bool:
        """Install Windows WH_MOUSE_LL + WH_KEYBOARD_LL hooks on a background thread."""
        if not WIN or self._running:
            return False
        ready = threading.Event()
        self._running = True

        def _pump():
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            self._thread_id = kernel32.GetCurrentThreadId()

            class POINT(ctypes.Structure):
                _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

            class MSLLHOOKSTRUCT(ctypes.Structure):
                _fields_ = [
                    ("pt", POINT),
                    ("mouseData", wintypes.DWORD),
                    ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.c_void_p),
                ]

            class KBDLLHOOKSTRUCT(ctypes.Structure):
                _fields_ = [
                    ("vkCode", wintypes.DWORD),
                    ("scanCode", wintypes.DWORD),
                    ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.c_void_p),
                ]

            HOOKPROC = ctypes.WINFUNCTYPE(
                ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM
            )

            def _mouse_proc(nCode, wParam, lParam):
                if nCode >= 0 and wParam == WM_MOUSEMOVE:
                    info = ctypes.cast(lParam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                    injected = bool(info.flags & LLMHF_INJECTED)
                    self.on_mouse_move(info.pt.x, info.pt.y, injected=injected)
                return user32.CallNextHookEx(None, nCode, wParam, lParam)

            def _kbd_proc(nCode, wParam, lParam):
                if nCode >= 0 and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                    info = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                    injected = bool(info.flags & LLKHF_INJECTED)
                    self.on_key_down(info.vkCode, injected=injected)
                return user32.CallNextHookEx(None, nCode, wParam, lParam)

            mouse_cb = HOOKPROC(_mouse_proc)
            kbd_cb = HOOKPROC(_kbd_proc)
            h_mouse = user32.SetWindowsHookExW(WH_MOUSE_LL, mouse_cb, None, 0)
            h_kbd = user32.SetWindowsHookExW(WH_KEYBOARD_LL, kbd_cb, None, 0)
            self._hooks = [h for h in (h_mouse, h_kbd) if h]
            ready.set()

            msg = wintypes.MSG()
            while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))

            for h in self._hooks:
                try:
                    user32.UnhookWindowsHookEx(h)
                except Exception:
                    pass
            self._hooks.clear()

        self._thread = threading.Thread(target=_pump, name="alcedra-preempt", daemon=True)
        self._thread.start()
        ready.wait(timeout=1.0)
        return bool(self._hooks)

    def stop(self) -> None:
        self._running = False
        if WIN and self._thread_id:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            except Exception:
                pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)


class SensitiveWindowMasker:
    """Detects sensitive windows (password managers, banking, incognito) and masks/skips capture."""

    def __init__(
        self,
        extra_patterns: Optional[Sequence[str]] = None,
        action: str = "skip",
    ):
        raw = list(DEFAULT_SENSITIVE_PATTERNS) + list(extra_patterns or [])
        self.patterns = [re.compile(p, re.I) for p in raw if p]
        self.action = action if action in ("skip", "mask") else "skip"

    def match(self, app: str = "", title: str = "", url: str = "") -> Tuple[bool, str]:
        haystack = " ".join(x for x in (app, title, url) if x)
        if not haystack:
            return False, ""
        for pat in self.patterns:
            m = pat.search(haystack)
            if m:
                return True, m.group(0)
        return False, ""

    def capture_decision(self, app: str = "", title: str = "", url: str = "") -> Dict[str, object]:
        hit, matched = self.match(app=app, title=title, url=url)
        if not hit:
            return {"sensitive": False, "action": "allow", "matched": ""}
        return {"sensitive": True, "action": self.action, "matched": matched}

    def mask_text_lines(self, lines: Sequence[str], app: str = "", title: str = "", url: str = "") -> List[str]:
        hit, matched = self.match(app=app, title=title, url=url)
        if not hit:
            return list(lines)
        return [f"[REDACTED: sensitive window ({matched})]"]


class ApprovalProcessGate:
    """Spawns an independent child process (`approval_dialog.py`) for irreversible high-risk actions."""

    def __init__(
        self,
        dialog_script: Optional[str] = None,
        timeout_sec: int = 60,
        runner: Optional[Callable[[Dict[str, object]], Tuple[bool, int, str]]] = None,
    ):
        self.dialog_script = dialog_script or os.path.join(HERE, "approval_dialog.py")
        self.timeout_sec = int(timeout_sec)
        self._runner = runner

    @staticmethod
    def classify_risk(
        op: str,
        label: str = "",
        text: str = "",
        title: str = "",
        url: str = "",
    ) -> Tuple[bool, str]:
        op_l = str(op or "").strip().lower()
        if op_l in ("delete", "overwrite", "send", "pay", "shell", "exec", "run_command"):
            return True, op_l
        blob = " ".join(str(x or "") for x in (op, label, text, title, url))
        for category, pat in HIGH_RISK_RULES:
            if pat.search(blob):
                return True, category
        return False, ""

    def request_approval(
        self,
        payload: Dict[str, object],
        extra_args: Optional[Sequence[str]] = None,
    ) -> Tuple[bool, int, str]:
        """Run approval dialog in an independent child process. Returns (approved, exit_code, detail)."""
        if self._runner is not None:
            return self._runner(payload)
        if not os.path.isfile(self.dialog_script):
            return False, 3, "approval dialog script missing (fail-closed)"
        cmd = [
            sys.executable,
            self.dialog_script,
            "--timeout",
            str(self.timeout_sec),
            "--payload",
            json.dumps(payload, ensure_ascii=False),
        ]
        if extra_args:
            cmd.extend(extra_args)
        try:
            proc = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_sec + 5,
            )
        except subprocess.TimeoutExpired:
            return False, 3, "approval dialog timed out"
        except OSError as e:
            return False, 3, f"failed to launch approval process: {e}"
        if proc.returncode == 0:
            return True, 0, (proc.stdout or "").strip() or "approved"
        return False, 3, (proc.stdout or proc.stderr or "denied by user").strip()


@dataclass
class GateDecision:
    allowed: bool
    exit_code: int
    reason: str = ""
    requires_approval: bool = False
    guide_only: bool = False
    sensitive_action: str = "allow"
    risk_category: str = ""


class SafetyGate:
    """Unified out-of-model safety gate enforced across CLI, MCP, REST, and Voice Daemon."""

    def __init__(
        self,
        mode: SafetyMode = SafetyMode.READ_ONLY,
        token: Optional[CancellationToken] = None,
        input_tracker: Optional[InputStateTracker] = None,
        masker: Optional[SensitiveWindowMasker] = None,
        approval_gate: Optional[ApprovalProcessGate] = None,
    ):
        self.mode = SafetyMode.parse(mode, default=SafetyMode.READ_ONLY)
        self.token = token or CancellationToken()
        self.input_tracker = input_tracker or InputStateTracker(send_os_release=WIN)
        self.token.register_release_callback(self.input_tracker.release_all)
        self.masker = masker or SensitiveWindowMasker()
        self.approval_gate = approval_gate or ApprovalProcessGate()

    def set_mode(self, mode: SafetyMode, explicit_manual: bool = False) -> SafetyMode:
        target = SafetyMode.parse(mode, default=self.mode)
        if target == SafetyMode.FULL_AUTO and not explicit_manual:
            raise PermissionError("Full Auto mode requires explicit manual user opt-in.")
        self.mode = target
        return self.mode

    def check_capture(self, app: str = "", title: str = "", url: str = "") -> Dict[str, object]:
        if NEVER_APPS_RE.search(" ".join((app, title, url))):
            return {"sensitive": True, "action": "skip", "matched": "NEVER_APP"}
        return self.masker.capture_decision(app=app, title=title, url=url)

    def check_action(
        self,
        op: str,
        app: str = "",
        title: str = "",
        url: str = "",
        label: str = "",
        text: str = "",
        allow_approval_dialog: bool = True,
    ) -> GateDecision:
        if self.token.is_cancelled:
            return GateDecision(
                allowed=False,
                exit_code=8,
                reason=f"Emergency stop active: {self.token.reason}",
            )
        if NEVER_APPS_RE.search(" ".join((app, title, url))):
            return GateDecision(
                allowed=False,
                exit_code=2,
                reason="WeChat / WeCom automation is strictly forbidden (NEVER hard wall).",
            )
        cap = self.masker.capture_decision(app=app, title=title, url=url)
        if cap["sensitive"]:
            return GateDecision(
                allowed=False,
                exit_code=3,
                reason=f"Sensitive window matched ({cap['matched']}); action/capture blocked.",
                sensitive_action=str(cap["action"]),
            )

        op_l = str(op or "").strip().lower()
        is_mutating = op_l in MUTATING_OPS or op_l not in READ_ONLY_OPS

        if not is_mutating:
            return GateDecision(allowed=True, exit_code=0, reason="read_only_op")

        if self.mode == SafetyMode.READ_ONLY:
            return GateDecision(
                allowed=False,
                exit_code=3,
                reason=f"Blocked in Read-Only mode: '{op}' cannot click or type.",
            )

        if self.mode == SafetyMode.GUIDE:
            return GateDecision(
                allowed=False,
                exit_code=3,
                guide_only=True,
                reason=f"Blocked in Guide mode: '{op}' may only be highlighted on overlay, never clicked.",
            )

        is_high_risk, category = self.approval_gate.classify_risk(
            op=op_l, label=label, text=text, title=title, url=url
        )
        if is_high_risk and self.mode == SafetyMode.APPROVAL:
            if not allow_approval_dialog:
                return GateDecision(
                    allowed=False,
                    exit_code=3,
                    requires_approval=True,
                    risk_category=category,
                    reason=f"High-risk action ({category}) requires independent-process approval.",
                )
            approved, code, detail = self.approval_gate.request_approval(
                {
                    "op": op_l,
                    "app": app,
                    "title": title,
                    "url": url,
                    "target": label or text,
                    "category": category,
                }
            )
            if not approved:
                return GateDecision(
                    allowed=False,
                    exit_code=code or 3,
                    requires_approval=True,
                    risk_category=category,
                    reason=f"High-risk action ({category}) not approved: {detail}",
                )
            return GateDecision(
                allowed=True,
                exit_code=0,
                requires_approval=True,
                risk_category=category,
                reason="approved_out_of_process",
            )

        return GateDecision(allowed=True, exit_code=0, reason=f"allowed_in_{self.mode.value}")
