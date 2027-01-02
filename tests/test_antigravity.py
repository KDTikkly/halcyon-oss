"""Antigravity Edition tests: agy_model, --tier agy routing, guide preview, min_change skip, and safety invariants (offline)."""
import json
import os
import subprocess
import sys
import tempfile
import types

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.dont_write_bytecode = True

import agy_model as am
import halcyon as h

bad = []


def check(name, ok):
    if not ok:
        bad.append(name)


def stop(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except h.Stop as e:
        return e.code
    return None


def mk_args(**kw):
    base = dict(
        _mode="run",
        task="click save",
        app="Notepad",
        model=None,
        tier="auto",
        send_picture=False,
        dry_run=False,
        guide=False,
        read_only=False,
        quiet=True,
        allow=[],
        allow_app=[],
        on=[],
        show_private=False,
        see=False,
        allow_icons=False,
        turns=5,
        size=960,
        interval=0,
        no_grid=False,
        min_change=0.0,
        background=True,
        input_mode="virtual",
        stop_policy="hotkey",
        gamepad=False,
    )
    base.update(kw)
    return types.SimpleNamespace(**base)


orig_env = {k: os.environ.get(k) for k in ("GEMINI_FREE_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY")}
orig_paths = (h.CONFIG, h.USAGE, h.STATE, h.HALT)
orig_which = h.shutil.which
orig_am_which = am.shutil.which
orig_run = am.subprocess.run
orig_env_key = h.env_key

try:
    with tempfile.TemporaryDirectory() as t:
        h.CONFIG = os.path.join(t, "config.json")
        h.USAGE = os.path.join(t, "usage.json")
        h.STATE = os.path.join(t, "state.json")
        h.HALT = os.path.join(t, "stop")

        # 1. agy_model envelope and payload parsers
        noisy = (
            "warning: --mode plan has no effect while slash command expansion is disabled.\n"
            '{"status":"SUCCESS","response":"{\\"steps\\":[{\\"do\\":\\"done\\",\\"text\\":\\"ok\\"}]}","usage":{"total_tokens":1234}}\n'
        )
        env = am.extract_envelope(noisy)
        check("extract_envelope skips warning line", env.get("status") == "SUCCESS" and env["usage"]["total_tokens"] == 1234)
        p_raw = am.extract_json_payload(env["response"])
        check("extract_json_payload parses raw JSON", p_raw == {"steps": [{"do": "done", "text": "ok"}]})
        p_fence = am.extract_json_payload('Here you go:\n```json\n{"steps":[{"do":"wait"}]}\n```')
        check("extract_json_payload parses fenced JSON", p_fence == {"steps": [{"do": "wait"}]})

        # 2. AgyModel.plan CLI invocation contract
        seen_cmd = {}

        def fake_run(cmd, **kw):
            seen_cmd["cmd"] = list(cmd)
            seen_cmd["cwd"] = kw.get("cwd")
            schema_idx = cmd.index("--json-schema") + 1
            seen_cmd["schema_exists_during_call"] = os.path.exists(cmd[schema_idx])
            seen_cmd["schema_path"] = cmd[schema_idx]
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout='warning: test\n{"status":"SUCCESS","response":"{\\"steps\\":[{\\"do\\":\\"done\\",\\"text\\":\\"all set\\"}]}","usage":{"total_tokens":777}}\n',
                stderr="",
            )

        am.shutil.which = lambda name: "/fake/agy" if name == "agy" else None
        am.subprocess.run = fake_run
        planner = am.AgyModel()
        out = planner.plan("SYS", "USER", {"type": "object"})
        check("AgyModel.plan returns parsed steps", out == {"steps": [{"do": "done", "text": "all set"}]})
        check("AgyModel.plan uses gemini-helium-low + low effort + json-schema", (
            "--model" in seen_cmd["cmd"]
            and seen_cmd["cmd"][seen_cmd["cmd"].index("--model") + 1] == "gemini-helium-low"
            and seen_cmd["cmd"][seen_cmd["cmd"].index("--effort") + 1] == "low"
            and "--disable-slash-commands" in seen_cmd["cmd"]
            and seen_cmd["cmd"][seen_cmd["cmd"].index("--output-format") + 1] == "json"
            and seen_cmd["schema_exists_during_call"]
            and not os.path.exists(seen_cmd["schema_path"])
            and seen_cmd["cwd"] == tempfile.gettempdir()
        ))
        check("AgyModel tracks calls and tokens", planner.calls == 1 and planner.tokens == 777 and planner.last_tokens == 777)

        # 3. task_provider routing (override env_key so Windows Registry keys do not leak into tests)
        for k in orig_env:
            os.environ.pop(k, None)
        h.env_key = lambda name: os.environ.get(name, "").strip()
        h.shutil.which = lambda name: "/fake/agy" if name == "agy" else None

        tp_agy = h.task_provider("run", mk_args(tier="agy"))
        check("--tier agy selects agy backend", isinstance(tp_agy, dict) and "agy" in tp_agy and tp_agy["models"] == ["agy:gemini-helium-low"])
        check("--tier agy rejects send_picture", stop(h.task_provider, "run", mk_args(tier="agy", send_picture=True)) == 2)

        tp_fallback = h.task_provider("run", mk_args(tier="auto"))
        check("--tier auto falls back to agy with no API keys", isinstance(tp_fallback, dict) and "agy" in tp_fallback)

        os.environ["GEMINI_FREE_API_KEY"] = "free-key"
        os.environ["GEMINI_API_KEY"] = "paid-key"
        tp_dual = h.task_provider("run", mk_args(tier="auto"))
        check("--tier auto prefers dual Gemini API when keys exist", isinstance(tp_dual, dict) and "tiers" in tp_dual and "agy" not in tp_dual)
        check("--tier free bypasses agy", "tiers" in h.task_provider("run", mk_args(tier="free")))
        check("--tier paid bypasses agy", "tiers" in h.task_provider("run", mk_args(tier="paid")))

        with open(h.CONFIG, "w", encoding="utf-8") as f:
            json.dump({"prefer_agy": True, "agy": {"model": "gemini-4-hydrogen-low", "effort": "low"}}, f)
        tp_pref = h.task_provider("run", mk_args(tier="auto"))
        check("prefer_agy overrides API keys in auto mode", isinstance(tp_pref, dict) and tp_pref["models"] == ["agy:gemini-4-hydrogen-low"])

        h.shutil.which = lambda name: None
        check("--tier agy exits 2 when agy missing", stop(h.task_provider, "run", mk_args(tier="agy")) == 2)
        h.shutil.which = lambda name: "/fake/agy" if name == "agy" else None

        # 4. Halcyon.think() via agy_think records agy usage with $0 paid spend
        g = h.Halcyon.__new__(h.Halcyon)
        g.a = mk_args(tier="agy")
        g.api = h.task_provider("run", g.a)
        g.title, g.log, g.notes, g.png = "Notepad", [], [], None
        g.calls = g.tokens = 0
        g.t_model = g.cost = 0.0
        g.mask = h.Mask("", True)
        steps = g.think('Button "Save"')
        check("Halcyon.think via agy returns normalized steps", steps == [{"do": "done", "text": "all set", "_turn": 1}])
        us = h.load_usage()
        check("agy usage recorded with $0 paid spend", us["agy_calls"] == 1 and us["agy_tokens"] == 777 and h.paid_spent() == 0.0)
        summary = h.usage_summary()
        check("usage_summary exposes agy block", summary["agy"]["calls"] == 1 and summary["agy"]["tokens"] == 777)

        # 5. Guide preview mode (non-mutating)
        class FakeMutateHelper:
            def __init__(self):
                self.did = []

            def ask(self, q, wait=0):
                self.did.append(q)
                return {"ok": True, "out": "should not run"}

        gh = h.Halcyon.__new__(h.Halcyon)
        gh.a = mk_args(guide=True, dry_run=True)
        gh.api = None
        gh.ax = FakeMutateHelper()
        gh.path, gh.title, gh.name, gh.page, gh.here, gh.began, gh.allow = "/apps/Notepad.exe", "Notepad", "Notepad", "", "", 9e18, []
        gh.elems, gh.labels, gh.spots, gh.first, gh.saved, gh.salt = ['Button "Bold"'], ["Bold"], [], 1, None, "s"
        gh.mask = h.Mask("", True)
        ok_g, out_g = gh.run_step({"do": "press", "label": "Bold"})
        check("guide preview returns non-mutating message", ok_g and out_g == "guide preview (not executed)" and not gh.ax.did)

        # 6. Player.play() change-triggered frame skip (--min-change)
        class StaticFrameHelper:
            def __init__(self):
                self.frames = 0

            def ask(self, q, wait=0):
                op = q["op"]
                if op == "resolve":
                    return {"ok": True, "path": "/games/GameApp.exe", "title": "GameApp", "name": "GameApp"}
                if op == "open":
                    return {"ok": True, "pid": 9, "windows": 1}
                if op == "user_active":
                    return {"ok": True, "active": False}
                if op == "frame":
                    self.frames += 1
                    return {"ok": True, "jpg": "SlBH", "w": 800, "h": 600, "change": 0.1, "title": "GameApp"}
                return {"ok": True, "out": "ok"}

        gp = h.Player.__new__(h.Player)
        gp.a = mk_args(_mode="play", task="wait", app="GameApp", turns=5, min_change=1.0)
        gp.api = {"api": "openai", "base_url": "https://example.com", "key": "x", "models": ["m"], "tiers": {"paid": {"models": ["m"]}}, "paid_modes": ["play"], "paid_for_pictures": True, "hedge": False}
        gp.ax = StaticFrameHelper()
        gp.bg, gp.input_mode, gp.stop_policy, gp.pad = True, "virtual", "hotkey", None
        gp.path, gp.pid, gp.title, gp.name = "", 0, "", ""
        gp.notes, gp.page, gp.here, gp.began, gp.allow = [], "", "", 9e18, []
        gp.mask = h.Mask("", True)
        gp.spots, gp.first, gp.seeing, gp.blind = [], 0, False, ""
        gp.log, gp.elems, gp.labels, gp.menus, gp.find = [], [], [], [], ""
        gp.dirty, gp.calls, gp.tokens, gp.t_model, gp.saved, gp.cost = False, 0, 0, 0.0, None, 0.0
        gp.chain, gp.down, gp.model = ["paid:m"], {}, "paid:m"
        model_calls = []
        ans = iter([[{"do": "wait_ms", "ms": 10}], [{"do": "done", "text": "woke after 2 skips"}]])
        gp.ask_models = lambda user, how=None: (model_calls.append(len(user)), next(ans))[1]
        check("min_change skips 2 static frames and wakes on turn 4", stop(gp.play) == 0 and gp.ax.frames == 4 and len(model_calls) == 2)

        # 7. Safety invariants stay intact
        twc = h.dispatch_tool("halcyon_look", {"app": "WeChat"})
        check("WeChat NEVER hard wall intact", not twc["ok"] and twc["exit_code"] == 2)

        class FairBlockHelper:
            def ask(self, q, wait=0):
                if q["op"] == "fair":
                    return {"ok": False, "out": "this game has an anti-cheat, so no input is sent to it"}
                return {"ok": True}

        gh.ax = FairBlockHelper()
        gh.a = mk_args(guide=False, dry_run=False)
        check("Fair() anti-cheat hard wall intact", stop(gh.run_step, {"do": "pad_btn", "text": "a"}) == 2)
finally:
    h.CONFIG, h.USAGE, h.STATE, h.HALT = orig_paths
    h.shutil.which = orig_which
    h.env_key = orig_env_key
    am.shutil.which = orig_am_which
    am.subprocess.run = orig_run
    for k, v in orig_env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

print("failed:", bad) if bad else print("antigravity edition checks hold")
sys.exit(bool(bad))
