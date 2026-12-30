"""Understanding long videos, with a pretend helper and a pretend model."""
import json, os, re, sys, tempfile, threading, types
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")); sys.dont_write_bytecode = True
import halcyon as h
bad = []
def check(name, ok):
    if not ok: bad.append(name)
def text(t): return {"kind": "text", "text": t, "x": 1, "y": 1, "w": 80, "h": 20, "conf": 1}
class Film:
    """A video of an hour in which something flashes up from 1000 to 1010 s."""
    def __init__(self, length=3600): self.length, self.at, self.scans, self.hidden, self.old = length, [], 0, [], None
    def ask(self, q, wait=0):
        o = q["op"]
        if o == "video": self.old = None; return {"ok": True, "duration": self.length} if "none" not in q["file"] else {"ok": False, "out": "this computer cannot open this video"}
        if o == "scan":
            out = []
            for t in q["at"]: s = 1000 <= t < 1010; out.append(9 if self.old is not None and s != self.old else .1); self.old = s
            self.scans += len(out); return {"ok": True, "changes": out}
        if o == "still": self.at.append(q["at"]); return {"ok": True, "same": False, "change": 9, "w": 9, "h": 9, "items": [text("Title"), text("fake@example.com")]}
        if o == "picture": self.hidden.append(q["hide"]); return {"ok": True, "jpg": "SlBH"}
def film(answers, notes=lambda t: [{"t": t, "what": "scene"}], helper=None, **k):
    a = types.SimpleNamespace(**{**dict(task="what?", file="/x/film.mp4", app=None, notes=None, start=None, end=None, frames=60, size=768, subtitles=None, save=None, quiet=True, allow=[], show_private=False), **k})
    g = h.Watcher.__new__(h.Watcher); g.a, g.ax, g.mask, g.began, g.model, g.chain, g.sent, g.last = a, helper or Film(), h.Mask("", True), 0, "m", ["m"], [], []
    if os.path.exists(h.HALT): g.began = os.path.getmtime(h.HALT) + 1
    answers, lock = iter(answers), threading.Lock()
    def ask(user, how):
        with lock:
            if how is g.MIND: g.last.append(user[0]); return next(answers, [])
            g.sent.append(user); return notes(h.seconds(re.search(r"^Time ([\d:]+)", user[1].strip())[1]))
    g.ask_models = ask; return g
def run(g):
    try: g.watch(); return 0
    except h.Stop as s: g.msg = s.msg; return s.code
sys.stdout, out = open(os.devnull, "w", encoding="utf-8"), sys.stdout
check("times", [h.seconds(x) for x in ("12:30", "1:02:30", "00:00:01,500", "75", "[2:05]", "x", None)] == [750, 3750, 1.5, 75, 125, None, None] and h.clock(3725) == "1:02:05" and h.clock(65) == "1:05")
g = film([[{"text": "a flash"}]]); check("answers", run(g) == 0 and g.done == "a flash")
check("a flash of ten seconds in an hour is looked at", any(1000 <= t < 1010 for t in g.ax.at) and g.ax.scans >= 700); check("the limit holds", len(g.ax.at) <= 60 and g.ax.at == sorted(g.ax.at))
sent = json.dumps(g.sent); check("private text is masked and painted over", "fake@example.com" not in sent and "[email-1]" in sent and all(x == [1] for x in g.ax.hidden))
check("text that stays is said once in a row", sent.count("Title") == 1); check("ten pictures at most in one question", all(sum(isinstance(p, dict) for p in u) <= 10 for u in g.sent))
g = film([[{"from": 100, "to": 130}], [{"text": "yes"}]]); check("a closer look", run(g) == 0 and sum(100 <= t <= 130 for t in g.ax.at) >= 40 and "1:40–2:10" in g.last[1] and "(closer)" in g.last[1])
g = film([[{"from": 100, "to": 130}]] * 5); check("not for ever", run(g) == 1 and len(g.last) <= 5)
n = [0]
def flaky(t): return [] if 600 < t < 1200 else [{"t": t, "what": "scene"}]
g = film([[{"text": "ok"}]], flaky); check("what was not watched is said", run(g) == 0 and "没有看成" in g.done and "could not be watched" in g.last[0])
check("no notes at all is an error", run(film([[{"text": "made up"}]], lambda t: [])) == 1); check("an unreadable file", run(film([], file="/x/none.mp4")) == 2)
g = film([[{"text": "x"}]], start="10:00", end="12:00"); check("a part only", run(g) == 0 and all(600 <= t <= 720 for t in g.ax.at))
d = tempfile.mkdtemp(); base = os.path.join(d, "film")
with open(base + ".srt", "w", encoding="utf-8") as f: f.write("1\n00:10:00,000 --> 00:10:03,000\n<i>Press the red</i>\nbutton\n\n2\n00:59:59,000 --> 01:00:00,000\n联系 13800138000\n")
g = film([[{"text": "x"}]], file=base + ".mp4", save=os.path.join(d, "t.md")); code = run(g); sent = json.dumps(g.sent, ensure_ascii=False)
check("subtitles beside the file are read once, and masked", code == 0 and sent.count("Press the red button") == 1 and "13800138000" not in sent and "联系 [phone-" in sent and "subtitles were read" in g.last[0])
g = film([[{"text": "again"}]], notes=os.path.join(d, "t.md")) if False else film([[{"text": "again"}]]); g.a.notes = os.path.join(d, "t.md"); check("a saved timeline answers without the video", run(g) == 0 and g.done == "again" and not g.ax.at and "scene" in g.last[0])
sys.stdout = out
print("failed:", bad) if bad else print("watching holds"); sys.exit(bool(bad))
