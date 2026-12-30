"""Game mode (play), direct mouse/ScanCode inputs, anti-cheat stops, and updater tests (no network)."""
import io, json, os, sys, tempfile, types, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
sys.dont_write_bytecode = True
import halcyon as h

bad = []
def check(name, ok):
    if not ok: bad.append(name)

def stop(fn, *args, **kwargs):
    try: fn(*args, **kwargs)
    except h.Stop as e: return e.code
    return None

def game_args(**k):
    return types.SimpleNamespace(**{**dict(
        _mode="play", task="finish game", app="GameApp", model=None, tier="auto",
        turns=5, size=960, interval=0, no_grid=False, dry_run=False, quiet=True,
        read_only=False, allow=[], allow_app=[], on=[], show_private=False, see=False,
        allow_icons=False, send_picture=False
    ), **k})

class FakeGameHelper:
    def __init__(self, anticheat=False, user_wins=False, change=25.0):
        self.did = []
        self.anticheat = anticheat
        self.user_wins = user_wins
        self.change = change
    def ask(self, q, wait=0):
        op = q["op"]
        self.did.append(q)
        if op == "trusted": return {"ok": True, "trusted": True, "sees": True}
        if op == "resolve": return {"ok": True, "path": "/games/GameApp.exe", "title": "GameApp", "name": "GameApp"}
        if op == "open": return {"ok": True, "pid": 123, "windows": 1}
        if op == "user_active": return {"ok": True, "active": False}
        if op == "frame": return {"ok": True, "jpg": "SlBH", "w": 800, "h": 600, "change": self.change, "title": "GameApp"}
        if op in ("click_xy", "drag", "move", "move_rel", "hold", "key"):
            if self.user_wins: return {"ok": False, "out": "user_wins"}
            if self.anticheat: return {"ok": False, "out": "this game has an anti-cheat, so no input is sent to it"}
            return {"ok": True, "out": "ok"}
        return {"ok": True, "out": "ok"}

# 1. tidy_game & GAME_DO
check("tidy_game accepts game ops", all(h.tidy_game({"do": d}) for d in ("click_xy", "drag", "move", "move_rel", "hold", "key", "wait_ms", "note", "done", "ask")))
check("tidy_game rejects non-game ops", h.tidy_game({"do": "set", "label": "x", "text": "y"}) is None and h.tidy_game({"do": "menu", "text": "File"}) is None)

# 2. Player.play() end-to-end with pretend helper & vision model
def make_player(answers, helper=None, **k):
    g = h.Player.__new__(h.Player)
    g.a = game_args(**k)
    g.api = {"api": "openai", "base_url": "https://example.com", "key": "x", "models": ["m"], "tiers": {"free": {"models": ["m"]}, "paid": {"models": ["m"]}}, "paid_modes": ["watch", "play"], "paid_for_pictures": True, "hedge": False}
    g.ax = helper or FakeGameHelper()
    g.path, g.pid, g.title, g.name = "", 0, "", ""
    g.notes, g.page, g.here, g.began, g.allow = [], "", "", 0, []
    g.mask = h.Mask("", True)
    g.spots, g.first, g.seeing, g.blind = [], 0, False, ""
    g.log, g.elems, g.labels, g.menus, g.find = [], [], [], [], ""
    g.dirty, g.calls, g.tokens, g.t_model, g.saved, g.cost = False, 0, 0, 0.0, None, 0.0
    g.chain, g.down, g.model = h.build_chain(g.a, g.api), {}, "paid:m"
    g.sent = []
    it = iter(answers)
    def ask_models(user, how=None):
        g.sent.append(user)
        return next(it)
    g.ask_models = ask_models
    return g

hlp = FakeGameHelper()
p = make_player([
    [
        {"do": "click_xy", "x": 250, "y": 300},
        {"do": "drag", "x": 250, "y": 700, "x2": 750, "y2": 700, "ms": 300},
        {"do": "hold", "text": "d", "ms": 600},
        {"do": "key", "text": "space"},
        {"do": "wait_ms", "ms": 20},
    ],
    [{"do": "done", "text": "全部完成"}],
], helper=hlp)
check("play executes batch and exits 0 on done", stop(p.play) == 0)
ops = [q["op"] for q in hlp.did]
check("frame sent and game ops dispatched", "frame" in ops and "click_xy" in ops and "drag" in ops and "hold" in ops and "key" in ops)
key_call = next(q for q in hlp.did if q["op"] == "key")
check("play defaults to ScanCode for key", key_call.get("scan") is True)
check("frame JPEG passed to vision model", any(isinstance(x, dict) and x.get("jpg") == "SlBH" for x in p.sent[0]))

# 3. ask returns 5
p_ask = make_player([[{"do": "ask", "text": "是否确认购买？"}]])
check("play exits 5 on ask", stop(p_ask.play) == 5)

# 4. anti-cheat error stops with exit 2
p_ac = make_player([[{"do": "click_xy", "x": 500, "y": 500}]], helper=FakeGameHelper(anticheat=True))
check("anti-cheat returns exit 2", stop(p_ac.play) == 2)

# 5. HALT stop returns 130
with tempfile.TemporaryDirectory() as t:
    orig_halt = h.HALT
    h.HALT = os.path.join(t, "stop")
    try:
        open(h.HALT, "w").close()
        os.utime(h.HALT, (time_now := 1000.0, time_now))
        p_halt = make_player([[{"do": "done", "text": "nope"}]])
        p_halt.began = 1.0
        check("stop halts play with exit 130", stop(p_halt.play) == 130)
    finally:
        h.HALT = orig_halt

# 6. Safety & Skydive vs strict interception policy
p_ro = make_player([], read_only=True)
p_ro.path, p_ro.title = "/games/GameApp.exe", "GameApp"
check("read-only blocks game input", not p_ro.run_step({"do": "click_xy", "x": 100, "y": 100})[0])

# Strict policy keeps blanket CHAT/SETTINGS block
p_chat = make_player([])
p_chat.api["interception_policy"] = "strict"
p_chat.path, p_chat.title, p_chat.name = "/apps/Slack.exe", "Slack", "Slack"
check("strict policy blocks game input on chat app", stop(p_chat.run_step, {"do": "click_xy", "x": 100, "y": 100}) == 3)

p_set = make_player([])
p_set.api["interception_policy"] = "strict"
p_set.path, p_set.title, p_set.name = "/apps/Settings.exe", "System Settings", "Settings"
check("strict policy blocks game input on settings app", stop(p_set.run_step, {"do": "hold", "text": "space", "ms": 200}) == 3)

# Skydive policy uses action-level review (risky=true pauses with exit 3) + User Wins (exit 8)
p_sky = make_player([])
p_sky.api["interception_policy"] = "skydive"
p_sky.path, p_sky.title, p_sky.name = "/apps/GameApp.exe", "GameApp", "GameApp"
check("skydive policy pauses on risky action with exit 3", stop(p_sky.run_step, {"do": "click_xy", "x": 100, "y": 100, "risky": True}) == 3)

p_uw = make_player([[{"do": "click_xy", "x": 500, "y": 500}]], helper=FakeGameHelper(user_wins=True))
check("user_wins yields control with exit 8", stop(p_uw.play) == 8)

# Skydive 2-frame context, cyan marker, coordinate log, low-change warning & live steer
with tempfile.TemporaryDirectory() as t:
    orig_steer = h.STEER
    h.STEER = os.path.join(t, "steer.jsonl")
    try:
        with open(h.STEER, "w", encoding="utf-8") as f:
            f.write(json.dumps({"t": 50.0, "text": "先拖蓝色方块"}) + "\n")
        hlp2 = FakeGameHelper(change=0.2)
        p2 = make_player([
            [{"do": "drag", "x": 250, "y": 700, "x2": 750, "y2": 700, "ms": 300}],
            [{"do": "done", "text": "ok"}],
        ], helper=hlp2)
        p2.began = 1.0
        check("skydive play finishes turn 2", stop(p2.play) == 0)
        frames = [q for q in hlp2.did if q["op"] == "frame"]
        check("second frame includes cyan drag marker", len(frames) == 2 and "mark" not in frames[0] and frames[1].get("mark", {}).get("kind") == "drag")
        check("coordinate log includes exact drag coords", "(250,700)->(750,700)" in "\n".join(p2.log))
        check("second prompt includes 2 frames, steer, and low-change warning",
              "Previous frame:" in p2.sent[1][1] and "LIVE USER STEER" in p2.sent[1][0] and "先拖蓝色方块" in p2.sent[1][0] and "barely changed" in p2.sent[1][0])
    finally:
        h.STEER = orig_steer

p_wc = make_player([], app="WeChat")
check("WeChat refused in play", stop(p_wc.play) == 2)

# 7. Routing: play defaults to paid, supports --tier free
api = p.api
check("play defaults to paid tier", h.build_chain(game_args(_mode="play", tier="auto"), api) == ["paid:m"])
check("play allows --tier free", h.build_chain(game_args(_mode="play", tier="free"), api) == ["free:m"])

# 8. Updater version compare & zipball apply (preserving config.json & usage.json)
check("ver_tuple compares semver", h.ver_tuple("v0.3.0") > h.ver_tuple("0.2.9") and h.ver_tuple("1.0.0") > h.ver_tuple("0.9.9"))
with tempfile.TemporaryDirectory() as t:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("KDTikkly-halcyon-oss-abc123/SKILL.md", "updated skill")
        zf.writestr("KDTikkly-halcyon-oss-abc123/scripts/halcyon.py", "# updated")
        zf.writestr("KDTikkly-halcyon-oss-abc123/config.json", '{"bad":"overwrite"}')
    orig_fetch, orig_open, orig_upd = h.fetch_latest_release, h.urllib.request.urlopen, h.UPDATE_FILE
    h.UPDATE_FILE = os.path.join(t, "update.json")
    h.fetch_latest_release = lambda repo=h.REPO, timeout=15: {"latest": "0.9.9", "zip_url": "https://api.github.com/repos/KDTikkly/halcyon-oss/zipball/v0.9.9", "min_version": ""}
    h.urllib.request.urlopen = lambda *a, **kw: io.BytesIO(buf.getvalue())
    skill_dir = os.path.join(t, "skill")
    os.makedirs(skill_dir, exist_ok=True)
    with open(os.path.join(skill_dir, "config.json"), "w", encoding="utf-8") as f: f.write('{"keep":true}')
    try:
        ver, updated = h.apply_update(target_dir=skill_dir)
    finally:
        h.fetch_latest_release, h.urllib.request.urlopen, h.UPDATE_FILE = orig_fetch, orig_open, orig_upd
    check("apply_update updates allowed files and preserves config.json",
          ver == "0.9.9" and set(updated) == {"SKILL.md", "scripts/halcyon.py"} and open(os.path.join(skill_dir, "config.json"), encoding="utf-8").read() == '{"keep":true}')

# 9. Mandatory update dialog & exit code 4 gating
with tempfile.TemporaryDirectory() as t:
    orig_upd, orig_cfg, orig_dlg, orig_apply, orig_hp = h.UPDATE_FILE, h.CONFIG, h.prompt_update_dialog, h.apply_update, h.helper_path
    h.UPDATE_FILE = os.path.join(t, "update.json")
    h.CONFIG = os.path.join(t, "config.json")
    import time
    applied = []
    h.apply_update = lambda *a, **kw: (applied.append(True), ("9.9.9", ["SKILL.md"]))[1]
    h.helper_path = lambda force=False: "/tmp/helper"
    with open(h.UPDATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"latest": "9.9.9", "min_version": "", "checked_at": time.time()}, f)
    try:
        # Decline default require_latest -> exit 4
        h.prompt_update_dialog = lambda cur, lat, must=False: False
        check("default require_latest declines with exit 4", stop(h.maybe_enforce_update, "run") == 4 and not applied)
        # Accept -> calls apply_update and exits 0
        h.prompt_update_dialog = lambda cur, lat, must=False: True
        check("accepting update dialog runs apply_update and exits 0", stop(h.maybe_enforce_update, "run") == 0 and len(applied) == 1)
        # Opt-out require_latest: false allows continuing when above min_version
        with open(h.CONFIG, "w", encoding="utf-8") as f: json.dump({"require_latest": False}, f)
        h.prompt_update_dialog = lambda cur, lat, must=False: False
        check("require_latest false allows continuing without min_version", stop(h.maybe_enforce_update, "run") is None)
        # min_version still enforces exit 4 even when require_latest is false
        with open(h.UPDATE_FILE, "w", encoding="utf-8") as f:
            json.dump({"latest": "9.9.9", "min_version": "9.0.0", "checked_at": time.time()}, f)
        check("min_version still enforces exit 4 on decline", stop(h.maybe_enforce_update, "run") == 4)
    finally:
        h.UPDATE_FILE, h.CONFIG, h.prompt_update_dialog, h.apply_update, h.helper_path = orig_upd, orig_cfg, orig_dlg, orig_apply, orig_hp

print("failed:", bad) if bad else print("game mode and updater hold"); sys.exit(bool(bad))
