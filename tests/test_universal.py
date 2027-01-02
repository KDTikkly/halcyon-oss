"""Universal harness (MCP, REST bridge, presets), background play mode, and Antigravity plugin bundle tests (no network)."""
import http.server, io, json, os, queue, re, struct, sys, tempfile, threading, time, types, urllib.error, urllib.request
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.dont_write_bytecode = True
import alcedra as h

bad = []
def check(name, ok):
    if not ok: bad.append(name)

def stop(fn, *args, **kwargs):
    try: fn(*args, **kwargs)
    except h.Stop as e: return e.code
    return None

def http_req(url, method="GET", body=None, token=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    if token: headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        return e.code, (json.loads(raw) if raw else None)

orig_env = {k: os.environ.get(k) for k in ("GEMINI_API_KEY", "DEEPSEEK_API_KEY", "MINIMAX_API_KEY", "MOONSHOT_API_KEY", "DASHSCOPE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY")}
orig_paths = (h.CONFIG, h.USAGE, h.STATE, h.HALT, h.STEER, h.SERVER_TOKEN)

try:
    with tempfile.TemporaryDirectory() as t:
        h.CONFIG = os.path.join(t, "config.json")
        h.USAGE = os.path.join(t, "usage.json")
        h.STATE = os.path.join(t, "state.json")
        h.HALT = os.path.join(t, "stop")
        h.STEER = os.path.join(t, "steer.jsonl")
        h.SERVER_TOKEN = os.path.join(t, "server.token")

        # 1. All 7 cloud provider presets (no ollama on antigravity branch) + prices + string/dict tool_choice payload
        expected_presets = ("gemini", "deepseek", "minimax", "kimi", "qwen", "openai", "anthropic")
        check("all 7 cloud presets defined and ollama removed", all(k in h.PRESETS for k in expected_presets) and "ollama" not in h.PRESETS)
        for k in expected_presets:
            env_name = h.PRESETS[k].get("key_env")
            if env_name: os.environ[env_name] = f"test-{k}-secret"
            with open(h.CONFIG, "w", encoding="utf-8") as f: json.dump({"preset": k}, f)
            p = h.provider()
            check(f"preset {k} resolves cleanly", isinstance(p, dict) and bool(p.get("models")) and bool(p.get("base_url")))
            m0 = p["models"][0]
            check(f"preset {k} model has explicit price", m0 in h.PRICES and h.estimate_cost(m0, 1000, 1000) > 0)

        # Verify request() accepts string tool_choice (DeepSeek "required") without crashing
        captured_bodies = []
        orig_urlopen = h.urllib.request.urlopen
        def fake_urlopen(req, timeout=30):
            captured_bodies.append(json.loads(req.data.decode("utf-8")))
            return io.BytesIO(json.dumps({"choices": [{"message": {"tool_calls": [{"function": {"arguments": '{"steps":[{"do":"wait"}]}'}}]}}]}).encode("utf-8"))
        h.urllib.request.urlopen = fake_urlopen
        try:
            g = h.Halcyon.__new__(h.Halcyon)
            g.api = h.apply_preset({"preset": "deepseek", "key": "test-ds-key"})
            g.png = None
            g.HOW = (h.SYSTEM, h.TOOL, h.tidy, 1)
            box = queue.Queue()
            g.request("deepseek-chat", "hi", box)
            _, resp, err = box.get(timeout=2)
            check("deepseek string tool_choice payload valid", err is None and resp is not None and captured_bodies[-1].get("tool_choice") == "required")
            g.api = h.apply_preset({"preset": "anthropic", "key": "test-ant-key", "extra": {"tool_choice": {"type": "tool", "name": "ignored"}}})
            box2 = queue.Queue()
            g.request("claude-haiku-4-5", "hi", box2)
            _, resp2, err2 = box2.get(timeout=2)
            check("anthropic dict tool_choice rewrites name", err2 is None and resp2 is not None and captured_bodies[-1].get("tool_choice", {}).get("name") == "act")
        finally:
            h.urllib.request.urlopen = orig_urlopen

        # 2. MCP JSON-RPC protocol handlers
        init_r = h.handle_mcp_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
        check("mcp initialize response", init_r["id"] == 1 and init_r["result"]["protocolVersion"] == "2025-03-26" and init_r["result"]["serverInfo"]["version"] == h.__version__)
        check("mcp notification returns None", h.handle_mcp_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None)
        check("mcp ping ok", h.handle_mcp_message({"jsonrpc": "2.0", "id": 2, "method": "ping"}) == {"jsonrpc": "2.0", "id": 2, "result": {}})
        tl = h.handle_mcp_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
        tool_names = [x["name"] for x in tl["result"]["tools"]]
        check("mcp tools/list has all 9 alcedra tools", set(tool_names) == {"alcedra_look", "alcedra_do", "alcedra_guide", "alcedra_run", "alcedra_play", "alcedra_watch", "alcedra_steer", "alcedra_usage", "alcedra_stop"})
        tu = h.handle_mcp_message({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "alcedra_usage", "arguments": {}}})
        check("mcp tools/call alcedra_usage", not tu["result"]["isError"] and json.loads(tu["result"]["content"][0]["text"])["version"] == h.__version__)
        ts = h.handle_mcp_message({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "alcedra_steer", "arguments": {"text": "向右移动"}}})
        check("mcp tools/call alcedra_steer writes jsonl", not ts["result"]["isError"] and "向右移动" in open(h.STEER, encoding="utf-8").read())
        tst = h.handle_mcp_message({"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "alcedra_stop", "arguments": {}}})
        check("mcp tools/call alcedra_stop creates halt file", not tst["result"]["isError"] and os.path.exists(h.HALT))
        os.remove(h.HALT)
        tunk = h.handle_mcp_message({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "nope", "arguments": {}}})
        check("mcp unknown tool sets isError", tunk["result"]["isError"] is True)
        twc = h.dispatch_tool("alcedra_look", {"app": "WeChat"})
        check("mcp dispatch refuses WeChat with exit 2", not twc["ok"] and twc["exit_code"] == 2)

        # 3. REST Bridge & HTTP MCP on 127.0.0.1:0
        tok, _ = h.resolve_server_token()
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h.make_http_handler(tok))
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            base = f"http://127.0.0.1:{port}"
            st, body = http_req(f"{base}/health")
            check("REST /health ok without auth", st == 200 and body["version"] == h.__version__)
            st, _ = http_req(f"{base}/v1/tools")
            check("REST /v1/tools rejects missing bearer", st == 401)
            st, body = http_req(f"{base}/v1/tools", token=tok)
            check("REST /v1/tools returns OpenAI schemas", st == 200 and len(body["tools"]) == 9 and body["tools"][0]["type"] == "function")
            st, body = http_req(f"{base}/v1/usage", token=tok)
            check("REST /v1/usage returns summary", st == 200 and body["version"] == h.__version__)
            st, body = http_req(f"{base}/v1/steer", method="POST", body={"text": "点击中间"}, token=tok)
            check("REST /v1/steer ok", st == 200 and body["ok"] is True)
            st, body = http_req(f"{base}/v1/execute", method="POST", body={"id": "call_1", "function": {"name": "alcedra_usage", "arguments": "{}"}}, token=tok)
            check("REST /v1/execute OpenAI tool_call ok", st == 200 and body["ok"] is True and body["tool_call_id"] == "call_1")
            st, body = http_req(f"{base}/mcp", method="POST", body={"jsonrpc": "2.0", "id": 11, "method": "tools/list"}, token=tok)
            check("HTTP /mcp tools/list ok", st == 200 and len(body["result"]["tools"]) == 9)
            st, _ = http_req(f"{base}/mcp", method="POST", body={"jsonrpc": "2.0", "method": "notifications/initialized"}, token=tok)
            check("HTTP /mcp notification returns 202", st == 202)
            st, body = http_req(f"{base}/v1/stop", method="POST", body={}, token=tok)
            check("REST /v1/stop ok", st == 200 and os.path.exists(h.HALT))
        finally:
            srv.shutdown()
            srv.server_close()

        # Refuse remote bind without --allow-remote
        check("serve_http blocks 0.0.0.0 without allow_remote", stop(h.serve_http, "0.0.0.0", 0, "tok", False) == 2)

        # 4. Background play mode: bg=True, fast=False, no user_active abort on mouse, low-change warning after 2 static turns
        class FakeBgHelper:
            def __init__(self): self.did = []
            def ask(self, q, wait=0):
                self.did.append(q)
                op = q["op"]
                if op == "resolve": return {"ok": True, "path": "/games/GameApp.exe", "title": "GameApp", "name": "GameApp"}
                if op == "open": return {"ok": True, "pid": 42, "windows": 1}
                if op == "user_active": return {"ok": True, "active": False}  # hotkey policy ignores mouse move
                if op == "fair": return {"ok": True, "fair": True}
                if op == "frame": return {"ok": True, "jpg": "SlBH", "w": 800, "h": 600, "change": 0.1, "title": "GameApp"}
                return {"ok": True, "out": "clicked (bg)"}
        bg_hlp = FakeBgHelper()
        gp = h.Player.__new__(h.Player)
        gp.a = types.SimpleNamespace(_mode="play", task="test bg", app="GameApp", model=None, tier="auto", turns=4, size=960, interval=0, no_grid=False, dry_run=False, quiet=True, read_only=False, allow=[], allow_app=[], on=[], show_private=False, see=False, allow_icons=False, send_picture=False, background=True, input_mode="virtual", stop_policy="hotkey", gamepad=False)
        gp.api = {"api": "openai", "base_url": "https://example.com", "key": "x", "models": ["m"], "tiers": {"paid": {"models": ["m"]}}, "paid_modes": ["watch", "play"], "paid_for_pictures": True, "hedge": False}
        gp.ax, gp.bg, gp.input_mode, gp.stop_policy, gp.pad = bg_hlp, True, "virtual", "hotkey", None
        gp.path, gp.pid, gp.title, gp.name = "", 0, "", ""
        gp.notes, gp.page, gp.here, gp.began, gp.allow = [], "", "", 9e18, []
        gp.mask = h.Mask("", True)
        gp.spots, gp.first, gp.seeing, gp.blind = [], 0, False, ""
        gp.log, gp.elems, gp.labels, gp.menus, gp.find = [], [], [], [], ""
        gp.dirty, gp.calls, gp.tokens, gp.t_model, gp.saved, gp.cost = False, 0, 0, 0.0, None, 0.0
        gp.chain, gp.down, gp.model = ["paid:m"], {}, "paid:m"
        sent = []
        ans = iter([
            [{"do": "click_xy", "x": 250, "y": 300}],
            [{"do": "hold", "text": "d", "ms": 200}],
            [{"do": "done", "text": "done"}],
        ])
        gp.ask_models = lambda user, how=None: (sent.append(user), next(ans))[1]
        check("background play completes under hotkey policy", stop(gp.play) == 0)
        frames = [q for q in bg_hlp.did if q["op"] == "frame"]
        clicks = [q for q in bg_hlp.did if q["op"] == "click_xy"]
        holds = [q for q in bg_hlp.did if q["op"] == "hold"]
        check("background play uses fast=False on frames", len(frames) == 3 and all(q["fast"] is False for q in frames))
        check("background play passes bg=True on click_xy & hold", clicks and clicks[0].get("bg") is True and holds and holds[0].get("bg") is True)
        check("background play emits virtual PostMessage fallback warning on turn 3", "Virtual PostMessage mode" in sent[2][0])

        # 4b. v0.5.1 virtual-first defaults, hotkey stop policy, VirtualPad & fair gate, and dashboard
        check("default stop_policy is hotkey", h.stop_policy_of() == "hotkey")
        if h.WIN:
            check("default play input_mode on Windows is virtual", h.input_mode_of(None, "play") == "virtual")
        check("tidy_game accepts gamepad ops", all(h.tidy_game({"do": d}) for d in ("pad_btn", "pad_stick", "pad_trigger")))
        check("format_game_step formats gamepad ops", "left" in h.format_game_step({"do": "pad_stick", "stick": "left", "x": 0, "y": 1, "ms": 200}) and "'a'" in h.format_game_step({"do": "pad_btn", "text": "a", "ms": 100}))

        class FakePad:
            def __init__(self): self.calls = []
            def press_btn(self, t, ms=120): self.calls.append(("btn", t, ms)); return True, "ok"
            def move_stick(self, st, x, y, ms=400): self.calls.append(("stick", st, x, y)); return True, "ok"
            def pull_trigger(self, st, v, ms=250): self.calls.append(("trig", st, v)); return True, "ok"
            def close(self): self.calls.append(("close",))

        gp.pad = FakePad()
        ok_b, _ = gp.run_step({"do": "pad_btn", "text": "a", "ms": 80})
        ok_s, _ = gp.run_step({"do": "pad_stick", "stick": "left", "x": 0.5, "y": 1.0, "ms": 200})
        ok_t, _ = gp.run_step({"do": "pad_trigger", "stick": "right", "value": 0.8, "ms": 100})
        check("gamepad ops enforce fair check and dispatch to VirtualPad", ok_b and ok_s and ok_t and any(q["op"] == "fair" for q in bg_hlp.did) and len(gp.pad.calls) == 3)

        class AntiCheatPadHelper:
            def ask(self, q, wait=0):
                if q["op"] == "fair": return {"ok": False, "out": "this game has an anti-cheat, so no input is sent to it"}
                return {"ok": True}
        gp.ax = AntiCheatPadHelper()
        check("virtual gamepad still blocked on anti-cheat (exit 2)", stop(gp.run_step, {"do": "pad_btn", "text": "a"}) == 2)

        # Dashboard HTTP server test
        dsrv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h.make_dashboard_handler())
        dport = dsrv.server_address[1]
        dth = threading.Thread(target=dsrv.serve_forever, daemon=True); dth.start()
        try:
            st_html, _ = urllib.request.urlopen(f"http://127.0.0.1:{dport}/", timeout=5).status, True
            st_j, body_j = http_req(f"http://127.0.0.1:{dport}/api/usage")
            check("dashboard serves HTML and live usage JSON", st_html == 200 and st_j == 200 and body_j["version"] == h.__version__)
        finally:
            dsrv.shutdown(); dsrv.server_close()

        # 5. Antigravity Plugin Manifest & Bundle Validation
        pj = json.load(open(os.path.join(ROOT, "plugin.json"), encoding="utf-8"))
        allowed_keys = {"$schema", "name", "displayName", "description", "version", "disabled", "logo", "suggestedPrompts", "skills", "author", "homepage", "repository", "license", "keywords", "extensions"}
        check("plugin.json has only schema-allowed keys", set(pj.keys()).issubset(allowed_keys))
        check("plugin.json name is kebab-case & no forbidden prefix", bool(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", pj["name"])) and not pj["name"].startswith(("antigravity", "gemini", "claude", "cursor")))
        check("plugin.json version matches halcyon.__version__", pj["version"] == h.__version__)
        check("plugin.json suggestedPrompts <= 3", isinstance(pj.get("suggestedPrompts"), list) and 1 <= len(pj["suggestedPrompts"]) <= 3)

        logo_path = os.path.join(ROOT, *pj["logo"].split("/"))
        raw_png = open(logo_path, "rb").read()
        sig_ok = raw_png[:8] == b"\x89PNG\r\n\x1a\n"
        lw, lh, bit_depth, color_type = struct.unpack(">IIBB", raw_png[16:26])
        check("assets/logo.png is >=128px square RGBA PNG", sig_ok and lw == lh and lw >= 128 and color_type in (4, 6))

        mc = json.load(open(os.path.join(ROOT, "mcp_config.json"), encoding="utf-8"))
        check("mcp_config.json references mcp-launcher.mjs via PLUGIN_ROOT", "${PLUGIN_ROOT}/scripts/mcp-launcher.mjs" in json.dumps(mc))
        check("scripts/mcp-launcher.mjs exists", os.path.exists(os.path.join(ROOT, "scripts", "mcp-launcher.mjs")))
        rules_txt = open(os.path.join(ROOT, "rules", "AGENTS.md"), encoding="utf-8").read()
        check("rules/AGENTS.md has no YAML frontmatter", not rules_txt.startswith("---"))
        sk_txt = open(os.path.join(ROOT, "skills", "alcedra", "SKILL.md"), encoding="utf-8").read()
        check("skills/alcedra/SKILL.md name matches folder", bool(re.search(r"^name:\s*alcedra\s*$", sk_txt, re.M)))
        agent_path = os.path.join(ROOT, "agents", "alcedra-pilot.md")
        check("agents/alcedra-pilot.md exists with name", os.path.exists(agent_path) and bool(re.search(r"^name:\s*alcedra-pilot\s*$", open(agent_path, encoding="utf-8").read(), re.M)))
        run_tool = next(x for x in tl["result"]["tools"] if x["name"] == "alcedra_run")
        check("alcedra_run supports agy tier and guide preview", run_tool["inputSchema"]["properties"]["tier"]["enum"] == ["auto", "agy", "free", "paid"] and "guide" in run_tool["inputSchema"]["properties"])
        pyp_txt = open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8").read()
        check("pyproject.toml version matches PEP 440 1.0.0b1", f'version = "{h.__pep440_version__}"' in pyp_txt)
finally:
    h.CONFIG, h.USAGE, h.STATE, h.HALT, h.STEER, h.SERVER_TOKEN = orig_paths
    for k, v in orig_env.items():
        if v is None: os.environ.pop(k, None)
        else: os.environ[k] = v

print("failed:", bad) if bad else print("universal harness, background mode, and plugin bundle hold"); sys.exit(bool(bad))
