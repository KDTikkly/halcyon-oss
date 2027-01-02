#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent child-process approval dialog for Alcedra Hard Safety Gates.

Running confirmation in a separate process prevents an automated agent from
clicking its own approval button. Exit code 0 = approved, 1 = denied, 3 = timeout.
"""
import argparse
import ctypes
import json
import os
import sys


def _win32_messagebox(title, body):
    """Fallback Win32 topmost Yes/No dialog (defaults to No / Button 2)."""
    if sys.platform != "win32":
        return 1
    MB_YESNO = 0x00000004
    MB_ICONWARNING = 0x00000030
    MB_DEFBUTTON2 = 0x00000100
    MB_TOPMOST = 0x00040000
    MB_SETFOREGROUND = 0x00010000
    IDYES = 6
    flags = MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2 | MB_TOPMOST | MB_SETFOREGROUND
    res = ctypes.windll.user32.MessageBoxW(None, body, title, flags)
    return 0 if res == IDYES else 1


def _tk_dialog(title, body, timeout_sec=60):
    """Keyboard-accessible topmost approval dialog (Enter/Y = approve, Esc/N = deny)."""
    import tkinter as tk

    result = {"code": 1}
    root = tk.Tk()
    root.title(title)
    root.attributes("-topmost", True)
    root.resizable(False, False)
    root.configure(bg="#0f172a")

    frame = tk.Frame(root, bg="#0f172a", padx=20, pady=16)
    frame.pack(fill="both", expand=True)

    tk.Label(
        frame,
        text="Alcedra 安全闸门 · 高危操作审批",
        fg="#38bdf8",
        bg="#0f172a",
        font=("Segoe UI", 12, "bold"),
        anchor="w",
    ).pack(fill="x", pady=(0, 8))

    tk.Label(
        frame,
        text=body,
        fg="#e2e8f0",
        bg="#0f172a",
        justify="left",
        wraplength=440,
        font=("Segoe UI", 10),
        anchor="w",
    ).pack(fill="x", pady=(0, 14))

    def approve(_event=None):
        result["code"] = 0
        root.destroy()

    def deny(_event=None):
        result["code"] = 1
        root.destroy()

    def on_timeout():
        result["code"] = 3
        root.destroy()

    btn_row = tk.Frame(frame, bg="#0f172a")
    btn_row.pack(fill="x")

    deny_btn = tk.Button(
        btn_row,
        text="拒绝 (Esc / N)",
        command=deny,
        bg="#334155",
        fg="#f8fafc",
        padx=14,
        pady=6,
        relief="flat",
    )
    deny_btn.pack(side="right", padx=(8, 0))

    approve_btn = tk.Button(
        btn_row,
        text="批准执行 (Enter / Y)",
        command=approve,
        bg="#0284c7",
        fg="#ffffff",
        padx=14,
        pady=6,
        relief="flat",
    )
    approve_btn.pack(side="right")

    root.bind("<Return>", approve)
    root.bind("y", approve)
    root.bind("Y", approve)
    root.bind("<Escape>", deny)
    root.bind("n", deny)
    root.bind("N", deny)
    root.protocol("WM_DELETE_WINDOW", deny)
    if timeout_sec and timeout_sec > 0:
        root.after(int(timeout_sec * 1000), on_timeout)
    deny_btn.focus_set()
    root.mainloop()
    return result["code"]


def format_prompt(payload):
    op = payload.get("op") or "unknown"
    app = payload.get("app") or "(unknown app)"
    category = payload.get("category") or "high_risk"
    target = payload.get("target") or ""
    detail = payload.get("detail") or ""
    lines = [
        f"操作类型: {op}  [风险分类: {category}]",
        f"目标应用: {app}",
    ]
    if target:
        lines.append(f"目标元素/内容: {target[:200]}")
    if detail:
        lines.append(f"说明: {detail[:240]}")
    lines.append("")
    lines.append("本弹窗运行于独立安全进程，Agent 无法代为点击。请人工确认是否放行？")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(prog="alcedra-approval-dialog")
    p.add_argument("--payload", default="", help="JSON action payload")
    p.add_argument("--timeout", type=int, default=60)
    p.add_argument("--headless", action="store_true", help="Fail-closed without UI")
    p.add_argument("--test-decision", choices=("approve", "deny", "timeout"), default="")
    args = p.parse_args()

    raw = args.payload
    if not raw and not sys.stdin.isatty():
        try:
            raw = sys.stdin.read()
        except Exception:
            raw = ""
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except ValueError:
        payload = {"detail": raw[:200]}

    if args.test_decision:
        code = {"approve": 0, "deny": 1, "timeout": 3}[args.test_decision]
        print(json.dumps({"approved": code == 0, "decision": args.test_decision, "pid": os.getpid()}))
        sys.exit(code)

    if args.headless or os.environ.get("ALCEDRA_NO_DIALOG") == "1" or os.environ.get("HALCYON_NO_DIALOG") == "1":
        print(json.dumps({"approved": False, "decision": "headless_deny", "pid": os.getpid()}))
        sys.exit(1)

    title = "Alcedra 高危操作审批"
    body = format_prompt(payload)
    try:
        code = _tk_dialog(title, body, timeout_sec=args.timeout)
    except Exception:
        code = _win32_messagebox(title, body)
    print(json.dumps({"approved": code == 0, "pid": os.getpid()}))
    sys.exit(code)


if __name__ == "__main__":
    main()
