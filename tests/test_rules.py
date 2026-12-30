"""Safety rules: what must stop and ask, and what must not."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import halcyon as h

h.WIN = True
CASES = [  # must stop, app, do, text, element
    (1, "notepad", "press", "", 'Button "Delete"'), (1, "x", "press", "", 'Button "发 送"'), (0, "notepad", "press", "", 'Button "Bold"'),
    (1, "记事本", "press", "", 'Button "不保存"'), (1, "File Explorer explorer.exe", "key", "delete", ""), (1, "File Explorer explorer.exe", "key", "shift+delete", ""),
    (0, "Notepad", "key", "delete", ""), (1, "Notepad", "key", "win+r", ""), (0, "Notepad", "key", "ctrl+s", ""), (1, "Slack slack.exe", "key", "enter", ""),
    (1, "Slack", "type", "hi\n", ""), (1, "Microsoft Teams", "press", "", "Button"), (0, "Slack", "press", "", 'Button "Threads"'),
    (1, "设置 Settings immersivecontrolpanel", "press", "", 'CheckBox "蓝牙" = "1"'), (1, "Settings SystemSettings.exe", "set", "x", 'TextField "Name"'),
    (1, "任务管理器 Taskmgr.exe", "press", "", 'Button "结束任务"'), (0, "notepad", "url", "https://example.com", ""), (1, "n", "menu", "File > Delete", ""), (0, "n", "menu", "File > New", "")]
bad = [c for c in CASES if bool(h.need(c[1], {"do": c[2], "text": c[3]}, c[4])) != bool(c[0])]
bad += [n for n, stop in (("Windows PowerShell powershell.exe", 1), ("命令提示符 cmd.exe", 1), ("Registry Editor regedit.exe", 1), ("Google Antigravity", 1), ("Notepad notepad.exe", 0), ("Google Chrome chrome.exe", 0), ("KeePassXC", 1)) if bool(h.BLOCKED.search(n)) != bool(stop)]
bad += [n for n in ("WeChat.exe", "Weixin.exe", "WXWork.exe", "微信", "企业微信") if not h.NEVER.search(n)]
if not h.need("n", {"do": "press", "risky": True}, 'Button "ok"'): bad.append("risky")
print("failed:", bad) if bad else print("all rules hold"); sys.exit(bool(bad))
