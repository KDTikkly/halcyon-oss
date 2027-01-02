#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprehensive v1.0.0-beta acceptance tests for Alcedra:
1. Brand rename, version, SECURITY.md / PRIVACY.md & legacy migration notice
2. Out-of-model Hard Safety Gates (<=15ms physical preemption, 4 modes, independent-process approval, sensitive window masking)
3. Click-through Guide overlay (WS_EX_LAYERED | WS_EX_TRANSPARENT, WDA_EXCLUDEFROMCAPTURE, coordinate mapping, auto-destroy)
4. Four-state low-memory voice daemon, lazy ONNX STT/TTS, idle auto-unload, barge-in, tray & mute
5. Developer CLI: alcedra --version, alcedra doctor --json, alcedra connect <host>
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import tracemalloc

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.dont_write_bytecode = True

import alcedra as a
from cli_bridge import CONNECT_TARGETS, connect_host, run_doctor
from guide_overlay import (
    GUIDE_EX_STYLE,
    WDA_EXCLUDEFROMCAPTURE,
    WS_EX_LAYERED,
    WS_EX_TRANSPARENT,
    Annotation,
    GuideOverlay,
    MockOverlayBackend,
    map_annotation,
)
from safety_gate import (
    VK_ESCAPE,
    ApprovalProcessGate,
    CancellationToken,
    InputStateTracker,
    PhysicalPreemptMonitor,
    SafetyGate,
    SafetyMode,
    SensitiveWindowMasker,
)
from tray import TrayController
from voice_daemon import (
    AgentState,
    AsyncEventBus,
    LazyOnnxSTT,
    LazyOnnxTTS,
    SileroVADWakeword,
    VoiceDaemon,
    WasapiLoopbackAEC,
)

bad = []


def check(name, ok):
    if not ok:
        bad.append(name)


# ============================================================================
# 1. Brand rename, version & store compliance docs
# ============================================================================
ver_proc = subprocess.run(
    [sys.executable, os.path.join(ROOT, "scripts", "alcedra.py"), "--version"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
)
check("alcedra --version outputs 'Alcedra 1.0.0-beta'", ver_proc.returncode == 0 and ver_proc.stdout.strip() == "Alcedra 1.0.0-beta")

sec_txt = open(os.path.join(ROOT, "SECURITY.md"), encoding="utf-8").read()
priv_txt = open(os.path.join(ROOT, "PRIVACY.md"), encoding="utf-8").read()
check("SECURITY.md documents 4 modes, <=15ms preemption, independent approval", "Read-Only" in sec_txt and "15 ms" in sec_txt and "approval_dialog.py" in sec_txt)
check("PRIVACY.md contains What Leaves Your Computer matrix & local audio guarantee", "What Leaves Your Computer" in priv_txt and "Idle" in priv_txt and "Listening" in priv_txt and "never written to disk" in priv_txt)

# Legacy HALCYON_* env compatibility notice
os.environ.pop("ALCEDRA_TEST_KEY", None)
os.environ["HALCYON_TEST_KEY"] = "legacy-val"
val = a.env_compat("ALCEDRA_TEST_KEY", "HALCYON_TEST_KEY")
check("legacy HALCYON_* env fallback reads cleanly", val == "legacy-val")
os.environ.pop("HALCYON_TEST_KEY", None)

# ============================================================================
# 2. Hard Safety Gates: physical preemption (<=15ms), 4 modes, independent approval, sensitive windows
# ============================================================================
tok1 = CancellationToken()
tracker1 = InputStateTracker(send_os_release=False)
tok1.register_release_callback(tracker1.release_all)
tracker1.key_down("W")
tracker1.button_down("left")
mon1 = PhysicalPreemptMonitor(tok1, mouse_threshold_px=24.0)
check("first mouse sample sets baseline", not mon1.on_mouse_move(100, 100))
check("injected synthetic mouse move ignored", not mon1.on_mouse_move(500, 500, injected=True) and not tok1.is_cancelled)
t_ev = time.perf_counter_ns()
fired_mouse = mon1.on_mouse_move(140, 100, injected=False, ts_ns=t_ev)
mouse_latency_ms = tok1.latency_ms if tok1.latency_ms is not None else 999.0
check("physical mouse move cancels token in <=15ms & zeroes held inputs", fired_mouse and tok1.is_cancelled and mouse_latency_ms <= 15.0 and not tracker1.held_keys and not tracker1.held_buttons)

tok2 = CancellationToken()
tracker2 = InputStateTracker(send_os_release=False)
tok2.register_release_callback(tracker2.release_all)
tracker2.key_down("Space")
mon2 = PhysicalPreemptMonitor(tok2, esc_window_ms=450.0)
t0 = time.perf_counter_ns()
check("single Esc does not cancel", not mon2.on_key_down(VK_ESCAPE, ts_ns=t0) and not tok2.is_cancelled)
t1 = time.perf_counter_ns()
fired_esc = mon2.on_key_down(VK_ESCAPE, ts_ns=t1)
esc_latency_ms = tok2.latency_ms if tok2.latency_ms is not None else 999.0
check("double-tap Esc cancels token in <=15ms & zeroes held keys", fired_esc and tok2.is_cancelled and esc_latency_ms <= 15.0 and not tracker2.held_keys)

# Read-Only & Guide hard-block all clicks/typing
gate_ro = SafetyGate(mode=SafetyMode.READ_ONLY)
check("Read-Only allows look", gate_ro.check_action("look", app="Notepad").allowed)
check("Read-Only hard-blocks press", not gate_ro.check_action("press", app="Notepad", label="Save").allowed)
check("Read-Only hard-blocks type", not gate_ro.check_action("type", app="Notepad", text="hello").allowed)

gate_guide = SafetyGate(mode=SafetyMode.GUIDE)
dec_g = gate_guide.check_action("press", app="Notepad", label="OK")
check("Guide mode hard-blocks click and marks guide_only", (not dec_g.allowed) and dec_g.guide_only)

# Full Auto requires explicit manual flag
try:
    gate_ro.set_mode(SafetyMode.FULL_AUTO, explicit_manual=False)
    full_auto_guard_ok = False
except PermissionError:
    full_auto_guard_ok = True
check("Full Auto rejects non-explicit switch", full_auto_guard_ok)

# MCP dispatch_tool enforces SafetyGate (cannot bypass Read-Only)
mcp_blocked = a.dispatch_tool("alcedra_do", {"app": "Notepad", "steps": [{"do": "press", "label": "Save"}]})
check("MCP alcedra_do blocked in default Read-Only mode", (not mcp_blocked["ok"]) and mcp_blocked["exit_code"] == 3)

# Independent child-process approval dialog test (real subprocess, distinct PID)
parent_pid = os.getpid()
ap_gate = ApprovalProcessGate()
ok_deny, code_deny, out_deny = ap_gate.request_approval(
    {"op": "delete", "app": "Explorer", "target": "report.docx", "category": "delete_file"},
    extra_args=["--test-decision", "deny"],
)
deny_json = json.loads(out_deny)
check("independent process deny blocks action with distinct PID", (not ok_deny) and code_deny == 3 and deny_json["pid"] != parent_pid)

ok_app, code_app, out_app = ap_gate.request_approval(
    {"op": "delete", "app": "Explorer", "target": "report.docx", "category": "delete_file"},
    extra_args=["--test-decision", "approve"],
)
app_json = json.loads(out_app)
check("independent process approve allows action with distinct PID", ok_app and code_app == 0 and app_json["pid"] != parent_pid)

# Approval mode blocks high-risk action when not approved
gate_ap_deny = SafetyGate(
    mode=SafetyMode.APPROVAL,
    approval_gate=ApprovalProcessGate(runner=lambda payload: (False, 3, "user denied")),
)
dec_hr = gate_ap_deny.check_action("press", app="Mail", label="Send Email")
check("Approval mode blocks unapproved external send", (not dec_hr.allowed) and dec_hr.requires_approval and dec_hr.exit_code == 3)
check("Approval mode allows benign click without dialog", gate_ap_deny.check_action("press", app="Notepad", label="Font").allowed)

# Sensitive window blacklist
masker = SensitiveWindowMasker(extra_patterns=[r"Internal\s+HR\s+Payroll"])
check("1Password matched as sensitive", masker.capture_decision(app="1Password", title="Vault")["sensitive"] is True)
check("Incognito matched as sensitive", masker.capture_decision(app="Chrome", title="New Tab - Incognito")["sensitive"] is True)
check("Custom pattern matched as sensitive", masker.capture_decision(app="Chrome", title="Internal HR Payroll")["sensitive"] is True)
check("Masker redacts text lines on sensitive window", masker.mask_text_lines(["secret line"], app="Bitwarden")[0].startswith("[REDACTED:"))
check("Normal Notepad window allowed", masker.capture_decision(app="Notepad", title="notes.txt")["sensitive"] is False)

# ============================================================================
# 3. Guide Overlay: WS_EX_LAYERED | WS_EX_TRANSPARENT, WDA_EXCLUDEFROMCAPTURE, mapping & auto-destroy
# ============================================================================
mapped = map_annotation(
    Annotation(kind="rect", x=500, y=500, w=200, h=100, text="点这里", normalized=True),
    screen_w=1920,
    screen_h=1080,
    window_rect=(100, 50, 1000, 800),
)
check("Guide overlay maps normalized window coords accurately", mapped.x == 600 and mapped.y == 450 and mapped.w == 200 and mapped.h == 80)

mock_be = MockOverlayBackend()
ov = GuideOverlay(backend=mock_be, screen_size=(1920, 1080))
handle = ov.show(
    [
        Annotation(kind="rect", x=100, y=120, w=180, h=40, text="提交"),
        Annotation(kind="arrow", x=50, y=50, x2=100, y2=120),
    ],
    ttl_ms=120,
)
check("Guide overlay sets WS_EX_LAYERED | WS_EX_TRANSPARENT", bool(handle["ex_style"] & WS_EX_LAYERED) and bool(handle["ex_style"] & WS_EX_TRANSPARENT))
check("Guide overlay sets WDA_EXCLUDEFROMCAPTURE", handle["display_affinity"] == WDA_EXCLUDEFROMCAPTURE and handle["excluded_from_capture"] is True)
time.sleep(0.25)
check("Guide overlay auto-destroys after ttl_ms", handle["alive"] is False and handle["hwnd"] in mock_be.destroyed)

# ============================================================================
# 4. Four-State Low-Memory Voice Daemon, Lazy STT/TTS, Barge-in & Tray
# ============================================================================
tracemalloc.start()
bus = AsyncEventBus()
events = []
bus.subscribe("*", lambda ev: events.append(ev.topic))
stt = LazyOnnxSTT(idle_timeout_sec=30.0)
tts = LazyOnnxTTS(idle_timeout_sec=30.0)
daemon = VoiceDaemon(bus=bus, stt=stt, tts=tts, hot_window_sec=20.0)
idle_cur_bytes, idle_peak_bytes = tracemalloc.get_traced_memory()
tracemalloc.stop()

check("Idle state starts with zero cloud calls and unloaded STT/TTS", daemon.state == AgentState.IDLE and daemon.cloud_calls == 0 and (not stt.is_loaded) and (not tts.is_loaded))
check("Idle frame below VAD threshold keeps Idle & zero cloud calls", (not daemon.process_idle_frame(0.05, "Hey Alcedra")) and daemon.cloud_calls == 0 and not stt.is_loaded)
check("Idle wakeword transitions to Listening without cloud call", daemon.process_idle_frame(0.8, "Hey Alcedra") and daemon.state == AgentState.LISTENING and daemon.cloud_calls == 0)

t_now = 1000.0
turn_res = daemon.run_turn(
    "打开计算器",
    planner_fn=lambda text: {"steps": [{"do": "open", "app": "Calculator"}]},
    executor_fn=lambda plan, tok: "已打开计算器",
    now=t_now,
)
check("Four-state lifecycle completes Idle->Listening->Thinking->Executing->Idle", (
    turn_res["ok"]
    and daemon.state == AgentState.IDLE
    and AgentState.LISTENING in daemon.state_history
    and AgentState.THINKING in daemon.state_history
    and AgentState.EXECUTING in daemon.state_history
    and stt.is_loaded
    and tts.is_loaded
))
check("Hot follow-up window active within 20s without repeating wakeword", daemon.in_hot_window(now=t_now + 10.0) and daemon.process_idle_frame(0.7, wake_phrase="", now=t_now + 10.0))
daemon._transition(AgentState.IDLE, reason="test_reset")

# Idle timeout auto-unloads STT & TTS
gc_early = daemon.tick_idle_gc(now=t_now + 10.0)
check("STT/TTS stay loaded before idle timeout", (not gc_early["stt_unloaded"]) and (not gc_early["tts_unloaded"]))
gc_late = daemon.tick_idle_gc(now=t_now + 40.0)
check("STT/TTS auto-unload after idle timeout", gc_late["stt_unloaded"] and gc_late["tts_unloaded"] and (not stt.is_loaded) and (not tts.is_loaded))

# Barge-in '停' interrupts active token
daemon._transition(AgentState.EXECUTING, reason="test_barge")
check("Barge-in '停' cancels token and returns to Idle", daemon.handle_barge_in("停") and daemon.token.is_cancelled and daemon.state == AgentState.IDLE)

# WASAPI AEC placeholder hook
aec = WasapiLoopbackAEC()
cleaned = aec.process_frame([1.0, 0.5], [0.4, 0.2])
check("WasapiLoopbackAEC processes frames cleanly", cleaned == [0.8, 0.4] and aec.frames_processed == 1)

# Tray & physical mute
tray = TrayController(on_mute_toggle=daemon.set_muted)
s_idle = tray.snapshot()
s_exec = tray.set_agent_state(AgentState.EXECUTING)
s_guide = tray.set_safety_mode(SafetyMode.GUIDE)
check("Tray distinguishes states and safety modes", s_idle.title == "Alcedra" and s_idle.badge != s_exec.badge and "Guide" in s_guide.tooltip)
tray.toggle_mute()
check("Tray physical mute syncs with VoiceDaemon", tray.muted and daemon.muted and "[MUTED]" in tray.snapshot().tooltip)

# ============================================================================
# 5. Developer CLI: alcedra doctor --json & alcedra connect <host>
# ============================================================================
doc_proc = subprocess.run(
    [sys.executable, os.path.join(ROOT, "scripts", "alcedra.py"), "doctor", "--json"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=15,
)
doc_json = json.loads(doc_proc.stdout)
check("alcedra doctor --json returns complete diagnostics", (
    doc_proc.returncode == 0
    and doc_json["brand"] == "Alcedra"
    and doc_json["version"] == "1.0.0-beta"
    and "python" in doc_json
    and "windows_permissions" in doc_json
    and "audio" in doc_json
    and "onnx" in doc_json
    and "chrome_dom" in doc_json
))

with tempfile.TemporaryDirectory() as tmpdir:
    for target in CONNECT_TARGETS:
        res_dry = connect_host(target, dry_run=True, config_dir=tmpdir)
        check(f"connect {target} dry-run does not write disk", res_dry["ok"] and (not res_dry["written"]) and (not os.path.exists(res_dry["config_path"])))
        res_wr = connect_host(target, dry_run=False, config_dir=tmpdir)
        check(f"connect {target} writes valid JSON config", res_wr["ok"] and res_wr["written"] and os.path.isfile(res_wr["config_path"]))
        parsed = json.load(open(res_wr["config_path"], encoding="utf-8"))
        root_key = "mcp" if target == "opencode" else "mcpServers"
        check(f"connect {target} registers alcedra MCP server", "alcedra" in parsed.get(root_key, {}))

print(
    f"[metrics] mouse_preempt_latency={mouse_latency_ms:.3f}ms, "
    f"double_esc_latency={esc_latency_ms:.3f}ms, "
    f"idle_daemon_traced_mem={idle_cur_bytes / 1024.0:.1f}KB (peak {idle_peak_bytes / 1024.0:.1f}KB)"
)
if bad:
    print("FAILED:", bad)
    sys.exit(1)
print("v1.0.0-beta Alcedra checks hold")
