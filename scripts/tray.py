#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Windows system tray controller and global physical mute hotkey for Alcedra."""
import ctypes
import ctypes.wintypes as wintypes
import sys
import threading
from dataclasses import dataclass
from typing import Callable, Dict, Optional, Tuple

try:
    from safety_gate import SafetyMode
    from voice_daemon import AgentState
except ImportError:
    from .safety_gate import SafetyMode
    from .voice_daemon import AgentState

WIN = sys.platform == "win32"

MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
VK_M = 0x4D
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012

STATE_BADGES: Dict[AgentState, Tuple[str, str]] = {
    AgentState.IDLE: ("●", "#64748b"),
    AgentState.LISTENING: ("◉", "#06b6d4"),
    AgentState.THINKING: ("◎", "#f59e0b"),
    AgentState.EXECUTING: ("▶", "#10b981"),
}

MODE_LABELS: Dict[SafetyMode, str] = {
    SafetyMode.READ_ONLY: "Read-Only",
    SafetyMode.GUIDE: "Guide",
    SafetyMode.APPROVAL: "Approval",
    SafetyMode.FULL_AUTO: "Full Auto",
}


@dataclass
class TraySnapshot:
    title: str
    tooltip: str
    agent_state: str
    safety_mode: str
    muted: bool
    badge: str
    color: str


class TrayController:
    """Manages Alcedra system tray state presentation and global physical mute hotkey."""

    def __init__(
        self,
        agent_state: AgentState = AgentState.IDLE,
        safety_mode: SafetyMode = SafetyMode.READ_ONLY,
        muted: bool = False,
        on_mute_toggle: Optional[Callable[[bool], None]] = None,
    ):
        self.title = "Alcedra"
        self.agent_state = agent_state
        self.safety_mode = safety_mode
        self.muted = bool(muted)
        self._on_mute_toggle = on_mute_toggle
        self._lock = threading.Lock()
        self._hotkey_thread: Optional[threading.Thread] = None
        self._hotkey_tid: int = 0
        self._running = False

    def set_agent_state(self, state: AgentState) -> TraySnapshot:
        with self._lock:
            self.agent_state = state
        return self.snapshot()

    def set_safety_mode(self, mode: SafetyMode) -> TraySnapshot:
        with self._lock:
            self.safety_mode = mode
        return self.snapshot()

    def toggle_mute(self) -> bool:
        with self._lock:
            self.muted = not self.muted
            val = self.muted
        if self._on_mute_toggle is not None:
            try:
                self._on_mute_toggle(val)
            except Exception:
                pass
        return val

    def snapshot(self) -> TraySnapshot:
        with self._lock:
            badge, color = STATE_BADGES.get(self.agent_state, ("●", "#64748b"))
            mode_lbl = MODE_LABELS.get(self.safety_mode, "Read-Only")
            mute_txt = " [MUTED]" if self.muted else ""
            if self.muted:
                badge, color = "✕", "#ef4444"
            tooltip = f"Alcedra · {self.agent_state.value.title()} · {mode_lbl}{mute_txt}"
            return TraySnapshot(
                title=self.title,
                tooltip=tooltip[:127],
                agent_state=self.agent_state.value,
                safety_mode=self.safety_mode.value,
                muted=self.muted,
                badge=badge,
                color=color,
            )

    def start_mute_hotkey(self, hotkey_id: int = 0xA1CE) -> bool:
        """Register Windows global mute hotkey (Ctrl+Shift+M) on a background thread."""
        if not WIN or self._running:
            return False
        ready = threading.Event()
        registered = {"ok": False}
        self._running = True

        def _loop():
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            self._hotkey_tid = kernel32.GetCurrentThreadId()
            registered["ok"] = bool(
                user32.RegisterHotKey(None, hotkey_id, MOD_CONTROL | MOD_SHIFT, VK_M)
            )
            ready.set()
            msg = wintypes.MSG()
            while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and msg.wParam == hotkey_id:
                    self.toggle_mute()
            if registered["ok"]:
                try:
                    user32.UnregisterHotKey(None, hotkey_id)
                except Exception:
                    pass

        self._hotkey_thread = threading.Thread(
            target=_loop, name="alcedra-mute-hotkey", daemon=True
        )
        self._hotkey_thread.start()
        ready.wait(timeout=1.0)
        return registered["ok"]

    def stop_mute_hotkey(self) -> None:
        self._running = False
        if WIN and self._hotkey_tid:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._hotkey_tid, WM_QUIT, 0, 0)
            except Exception:
                pass
        if self._hotkey_thread and self._hotkey_thread.is_alive():
            self._hotkey_thread.join(timeout=1.0)
