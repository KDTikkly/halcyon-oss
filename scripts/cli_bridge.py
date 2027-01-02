#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Developer CLI helpers for Alcedra: `alcedra doctor` and `alcedra connect`."""
import ctypes
import importlib.util
import json
import os
import platform
import shutil
import sys
import urllib.request
from typing import Any, Dict, Optional

WIN = sys.platform == "win32"
HERE = os.path.dirname(os.path.abspath(__file__))

CONNECT_TARGETS = ("claude-code", "codex", "cursor", "antigravity", "opencode")


def _win_audio_input_devices() -> int:
    if not WIN:
        return -1
    try:
        return int(ctypes.windll.winmm.waveInGetNumDevs())
    except Exception:
        return -1


def _win_is_elevated() -> bool:
    if not WIN:
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _probe_cdp(port: int = 9222) -> Dict[str, Any]:
    url = f"http://127.0.0.1:{port}/json/list"
    try:
        with urllib.request.urlopen(url, timeout=0.6) as resp:
            tabs = json.loads(resp.read().decode("utf-8", errors="replace"))
            pages = [t for t in tabs if isinstance(t, dict) and t.get("type") == "page"]
            return {"reachable": True, "tabs": len(pages), "port": port}
    except Exception:
        return {"reachable": False, "tabs": 0, "port": port}


def run_doctor(
    version: str = "1.0.0-beta",
    pep440_version: str = "1.0.0b1",
    home_dir: Optional[str] = None,
    cdp_port: int = 9222,
    check_cdp: bool = True,
) -> Dict[str, Any]:
    """Inspect Python runtime, OS permissions, audio devices, ONNX readiness, and Chrome DOM."""
    home = home_dir or os.path.expanduser("~/.alcedra")
    legacy_home = os.path.expanduser("~/.halcyon")
    models_dir = os.path.join(home, "models")
    onnx_files = []
    if os.path.isdir(models_dir):
        for name in sorted(os.listdir(models_dir)):
            if name.lower().endswith(".onnx"):
                onnx_files.append(name)

    py_ok = sys.version_info >= (3, 8)
    node_path = shutil.which("node") or ""
    chrome_mjs = os.path.join(HERE, "chrome.mjs")
    cdp_info = _probe_cdp(cdp_port) if check_cdp else {"reachable": False, "tabs": 0, "port": cdp_port}

    wave_in = _win_audio_input_devices()
    onnxrt = importlib.util.find_spec("onnxruntime") is not None
    sherpa = importlib.util.find_spec("sherpa_onnx") is not None

    report: Dict[str, Any] = {
        "brand": "Alcedra",
        "version": version,
        "pep440_version": pep440_version,
        "ok": py_ok,
        "python": {
            "ok": py_ok,
            "version": platform.python_version(),
            "executable": sys.executable,
        },
        "windows_permissions": {
            "platform": sys.platform,
            "is_windows": WIN,
            "elevated_admin": _win_is_elevated(),
            "ui_automation_ready": True if WIN else False,
        },
        "audio": {
            "wasapi_supported": WIN,
            "input_device_count": wave_in,
            "ready": (wave_in > 0) if WIN else True,
        },
        "onnx": {
            "onnxruntime_installed": onnxrt,
            "sherpa_onnx_installed": sherpa,
            "models_dir": models_dir,
            "models_found": onnx_files,
            "ready": onnxrt and bool(onnx_files),
        },
        "chrome_dom": {
            "node_available": bool(node_path),
            "node_path": node_path,
            "chrome_mjs_exists": os.path.isfile(chrome_mjs),
            "cdp_port": cdp_info["port"],
            "cdp_reachable": cdp_info["reachable"],
            "tabs_count": cdp_info["tabs"],
        },
        "config": {
            "home_dir": home,
            "config_exists": os.path.isfile(os.path.join(home, "config.json")),
            "legacy_halcyon_detected": os.path.isdir(legacy_home),
        },
    }
    return report


def format_doctor_text(report: Dict[str, Any]) -> str:
    py = report["python"]
    wp = report["windows_permissions"]
    au = report["audio"]
    ox = report["onnx"]
    cd = report["chrome_dom"]
    cf = report["config"]
    lines = [
        f"Alcedra {report['version']} Doctor Report",
        f"- Python: {'OK' if py['ok'] else 'FAIL'} ({py['version']} @ {py['executable']})",
        f"- OS Permissions: platform={wp['platform']}, admin={wp['elevated_admin']}, uia_ready={wp['ui_automation_ready']}",
        f"- Audio: wasapi={au['wasapi_supported']}, input_devices={au['input_device_count']}",
        f"- ONNX Models: onnxruntime={ox['onnxruntime_installed']}, sherpa_onnx={ox['sherpa_onnx_installed']}, models={len(ox['models_found'])}",
        f"- Chrome DOM: node={cd['node_available']}, chrome_mjs={cd['chrome_mjs_exists']}, cdp(127.0.0.1:{cd['cdp_port']})={cd['cdp_reachable']} (tabs={cd['tabs_count']})",
        f"- Config: home={cf['home_dir']}, config_exists={cf['config_exists']}, legacy_halcyon={cf['legacy_halcyon_detected']}",
    ]
    return "\n".join(lines)


def _target_config_path(target: str, base_dir: Optional[str] = None) -> str:
    root = base_dir if base_dir is not None else os.path.expanduser("~")
    mapping = {
        "claude-code": os.path.join(root, ".claude.json"),
        "codex": os.path.join(root, ".codex", "mcp.json"),
        "cursor": os.path.join(root, ".cursor", "mcp.json"),
        "antigravity": os.path.join(root, ".gemini", "antigravity", "mcp_config.json"),
        "opencode": os.path.join(root, ".config", "opencode", "opencode.json"),
    }
    return mapping[target]


def build_mcp_entry(target: str, launcher_path: Optional[str] = None) -> Dict[str, Any]:
    launcher = os.path.abspath(launcher_path or os.path.join(HERE, "mcp-launcher.mjs"))
    if target == "opencode":
        return {
            "type": "local",
            "command": ["node", launcher],
            "enabled": True,
        }
    return {
        "command": "node",
        "args": [launcher],
    }


def connect_host(
    target: str,
    dry_run: bool = False,
    config_dir: Optional[str] = None,
    launcher_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate or merge Alcedra MCP configuration for the requested coding agent host."""
    norm = str(target or "").strip().lower()
    if norm not in CONNECT_TARGETS:
        raise ValueError(f"Unsupported host '{target}'. Choose one of: {', '.join(CONNECT_TARGETS)}")

    cfg_path = _target_config_path(norm, base_dir=config_dir)
    entry = build_mcp_entry(norm, launcher_path=launcher_path)
    root_key = "mcp" if norm == "opencode" else "mcpServers"

    existing: Dict[str, Any] = {}
    if os.path.isfile(cfg_path):
        try:
            with open(cfg_path, encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    existing = loaded
        except (ValueError, OSError):
            existing = {}

    section = existing.get(root_key)
    if not isinstance(section, dict):
        section = {}
    section["alcedra"] = entry
    existing[root_key] = section

    written = False
    if not dry_run:
        os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
        tmp = cfg_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, cfg_path)
        written = True

    return {
        "ok": True,
        "target": norm,
        "config_path": cfg_path,
        "dry_run": bool(dry_run),
        "written": written,
        "server_name": "alcedra",
        "entry": entry,
        "config": existing,
    }
