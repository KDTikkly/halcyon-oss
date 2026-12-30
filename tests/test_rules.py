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
CMS, CONSOLE, PLAIN = 'Window "Example CMS 管理后台 - Google Chrome"', 'Window "Plan" TextField "Address and search bar" = "console.example.com/plans"', 'Window "Untitled" TextField "地址和搜索栏" = "example.com"'
PAGES = [  # must stop, page, do, text, element
    (1, PLAIN, "press", "", 'PopUpButton "上线"'), (1, PLAIN, "press", "", 'Button "下 线"'), (1, PLAIN, "press", "", 'Button "立即推送"'), (1, PLAIN, "press", "", 'Button "审核通过"'), (1, PLAIN, "press", "", 'Button "駁回"'),
    (1, PLAIN, "press", "", 'Button "刪除"'), (1, PLAIN, "press", "", 'Button "發佈"'), (1, PLAIN, "press", "", 'Button "Push now"'), (1, PLAIN, "press", "", 'Seen "上线"'), (1, PLAIN, "menu", "内容 > 下线", ""),
    (0, CMS, "press", "", 'Button "推送管理"'), (0, CMS, "press", "", 'Button "内容精选推送"'), (0, CMS, "press", "", 'Button "文章审核"'), (0, CMS, "press", "", 'Button "热门列表"'), (0, CMS, "press", "", 'Button "查询"'), (0, CMS, "press", "", 'Text "未上线的内容"'),
    (0, CMS, "press", "", 'RadioButton "区域A"'), (0, CMS, "scroll", "down", ""), (0, CMS, "note", "上线", ""), (1, CMS, "press", "", 'Button "保存"'), (1, CMS, "press", "", 'Button "确 定"'), (1, CMS, "press", "", 'CheckBox "启用" = "0"'), (1, CMS, "key", "cmd+s", ""),
    (1, CONSOLE, "press", "", 'Button "儲存"'), (1, CONSOLE, "press", "", 'Button "Save and close"'), (0, PLAIN, "press", "", 'Button "保存"'), (0, PLAIN, "press", "", 'Button "OK"'), (0, PLAIN, "press", "", 'CheckBox "Bold" = "0"'), (0, PLAIN, "key", "cmd+s", "")]
bad += [c for c in PAGES if bool(h.need("Google Chrome", {"do": c[2], "text": c[3]}, c[4], c[1])) != bool(c[0])]

bad += [e for e, yes in (('TextField "智能搜索栏" = "console.example.com"', 1), ('TextField "Address and search bar" = "x"', 1), ('Window "CMS"', 1), ('TextField "标题" = "admin"', 0), ('Text "网址 console"', 0)) if bool(h.PAGE.match(e)) != bool(yes)]


def notes():
    """A cheap model that needs two pages must keep the first one, and may not note a page it has not seen."""
    class A: app, turns, dry_run, quiet, task = None, 6, False, True, "compare two pages"
    d = object.__new__(h.Halcyon); d.a, d.log, d.notes, d.page, d.title, d.calls, d.saved = A, [], [], "", "", 0, None
    d.look = lambda: "screen"; real, d.run_step = d.run_step, lambda s: real(s) if s["do"] == "note" else (True, "")
    turns = iter([[{"do": "note", "text": "page A: 7"}, {"do": "press", "label": "B"}, {"do": "note", "text": "page B: guess"}], [{"do": "note", "text": "page B: 9"}, {"do": "done", "text": "7 and 9"}]])
    d.think = lambda screen: next(turns)
    try: d.go()
    except h.Stop as s: return s.code == 0 and s.msg == "7 and 9" and d.notes == ["- page A: 7", "- page B: 9"]


if not notes(): bad.append("notes")
if not h.need("n", {"do": "press", "risky": True}, 'Button "ok"'): bad.append("risky")
print("failed:", bad) if bad else print("all rules hold"); sys.exit(bool(bad))
