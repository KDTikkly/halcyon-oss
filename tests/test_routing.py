"""Dual-key routing, monthly USD budget cap, and usage tracking tests (no network)."""
import io, json, os, queue, sys, tempfile, time, types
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

def args(**k):
    return types.SimpleNamespace(**{**dict(_mode="run", tier="auto", model=None, send_picture=False, quiet=True), **k})

orig_env = {k: os.environ.get(k) for k in ("GEMINI_FREE_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "MY_FREE", "MY_PAID")}
def clear_env():
    for k in orig_env: os.environ.pop(k, None)

def restore_env():
    clear_env()
    for k, v in orig_env.items():
        if v is not None: os.environ[k] = v

try:
    with tempfile.TemporaryDirectory() as t:
        h.CONFIG = os.path.join(t, "config.json")
        h.USAGE = os.path.join(t, "usage.json")
        h.STATE = os.path.join(t, "state.json")

        # 1. Dual-key explicit config
        clear_env()
        os.environ["MY_FREE"] = "free-test-key"
        os.environ["MY_PAID"] = "paid-test-key"
        with open(h.CONFIG, "w", encoding="utf-8") as f:
            json.dump({
                "free": {"key_env": "MY_FREE", "models": ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite"]},
                "paid": {"key_env": "MY_PAID", "models": ["gemini-3.1-flash-lite", "gemini-3.5-flash"]},
                "monthly_budget_usd": 10.0,
                "paid_modes": ["watch"],
                "paid_for_pictures": True,
                "hedge": False,
            }, f)
        api = h.provider()
        check("dual-key resolves both tiers", isinstance(api, dict) and set(api["tiers"]) == {"free", "paid"} and api["monthly_budget_usd"] == 10.0 and api["hedge"] is False)

        # 2. build_chain routing rules
        check("run prefers free then paid", h.build_chain(args(), api) == [
            "free:gemini-3.1-flash-lite", "free:gemini-3.5-flash-lite",
            "paid:gemini-3.1-flash-lite", "paid:gemini-3.5-flash",
        ])
        check("watch uses paid", h.build_chain(args(_mode="watch"), api) == ["paid:gemini-3.1-flash-lite", "paid:gemini-3.5-flash"])
        check("send_picture uses paid", h.build_chain(args(send_picture=True), api) == ["paid:gemini-3.1-flash-lite", "paid:gemini-3.5-flash"])
        check("--tier free uses free only", h.build_chain(args(tier="free"), api) == ["free:gemini-3.1-flash-lite", "free:gemini-3.5-flash-lite"])
        check("--tier paid uses paid only", h.build_chain(args(tier="paid"), api) == ["paid:gemini-3.1-flash-lite", "paid:gemini-3.5-flash"])
        check("paid-only explicit model routes to paid", h.build_chain(args(model="gemini-3.5-flash"), api) == ["paid:gemini-3.5-flash"])

        # 3. Paid-only when free env unset
        os.environ.pop("MY_FREE", None)
        paid_only = h.provider()
        check("paid-only when free key missing", set(paid_only["tiers"]) == {"paid"} and stop(h.build_chain, args(tier="free"), paid_only) == 2)

        # 4. Free-only when paid env unset
        os.environ["MY_FREE"] = "free-test-key"
        os.environ.pop("MY_PAID", None)
        free_only = h.provider()
        check("free-only when paid key missing", set(free_only["tiers"]) == {"free"} and stop(h.build_chain, args(tier="paid"), free_only) == 2)

        # 5. Zero-config auto dual-env
        os.remove(h.CONFIG)
        clear_env()
        os.environ["GEMINI_FREE_API_KEY"] = "f"
        os.environ["GEMINI_API_KEY"] = "p"
        auto_api = h.provider()
        check("auto dual-env detected", isinstance(auto_api, dict) and set(auto_api["tiers"]) == {"free", "paid"})

        # 6. Plain http refused on remote free/paid URLs
        clear_env()
        os.environ["MY_FREE"] = "f"
        with open(h.CONFIG, "w", encoding="utf-8") as f:
            json.dump({"free": {"base_url": "http://api.example.com/v1", "key_env": "MY_FREE", "models": ["m"]}}, f)
        check("plain http refused on tier", stop(h.provider) == 2)

        # 7. Failover from free to paid on 429 + 60s cooldown + no cross-tier hedge
        clear_env()
        os.environ["MY_FREE"] = "f"
        os.environ["MY_PAID"] = "p"
        with open(h.CONFIG, "w", encoding="utf-8") as f:
            json.dump({
                "free": {"key_env": "MY_FREE", "models": ["gemini-3.1-flash-lite"]},
                "paid": {"key_env": "MY_PAID", "models": ["gemini-3.1-flash-lite"]},
                "monthly_budget_usd": 1.0,
                "hedge": True,
            }, f)
        dual = h.provider()
        g = h.Halcyon.__new__(h.Halcyon)
        g.a, g.api, g.chain, g.down, g.calls, g.tokens, g.t_model, g.cost = args(), dual, h.build_chain(args(), dual), {}, 0, 0, 0.0, 0.0
        g.model = g.chain[0]
        seen_calls = []
        def fake_429(route, user, box, how=None):
            seen_calls.append(route)
            if route.startswith("free:"):
                box.put((route, None, "HTTP 429 RESOURCE_EXHAUSTED"))
            else:
                box.put((route, {
                    "usage": {"prompt_tokens": 1000, "completion_tokens": 500},
                    "choices": [{"message": {"tool_calls": [{"function": {"arguments": '{"steps":[{"do":"wait"}]}'}}]}}],
                }, None))
        g.request = fake_429
        t_start = time.time()
        steps = g.ask_models("hi")
        check("429 falls over to paid", steps == [{"do": "wait", "_turn": 1}] and seen_calls == ["free:gemini-3.1-flash-lite", "paid:gemini-3.1-flash-lite"])
        cd = time.time() - g.down.get("free:gemini-3.1-flash-lite", 0)
        check("429 cooldown is ~60s (stored ~240s old)", 235 <= cd <= 260)
        check("paid usage recorded accurately", abs(h.paid_spent() - 0.001) < 1e-7 and g.cost > 0 and h.load_usage()["paid_in"] == 1000 and h.load_usage()["paid_out"] == 500)

        # Ensure hedge does NOT cross from free into paid
        g2 = h.Halcyon.__new__(h.Halcyon)
        g2.a, g2.api, g2.chain, g2.down, g2.calls, g2.tokens, g2.t_model, g2.cost = args(), dual, ["free:gemini-3.1-flash-lite", "paid:gemini-3.1-flash-lite"], {}, 0, 0, 0.0, 0.0
        g2.model = g2.chain[0]
        crossed = []
        def slow_free(route, user, box, how=None):
            crossed.append(route)
            if route.startswith("free:"):
                time.sleep(0.05)
                box.put((route, {
                    "usage": {"prompt_tokens": 200, "completion_tokens": 50},
                    "choices": [{"message": {"tool_calls": [{"function": {"arguments": '{"steps":[{"do":"wait"}]}'}}]}}],
                }, None))
        g2.request = slow_free
        orig_hedge = h.HEDGE[:]
        h.HEDGE[:] = [0.01, 0.02]
        try:
            steps2 = g2.ask_models("hi")
        finally:
            h.HEDGE[:] = orig_hedge
        check("no speculative hedge across free->paid", len(steps2) == 1 and crossed == ["free:gemini-3.1-flash-lite"])
        check("free usage does not increase paid_usd", abs(h.paid_spent() - 0.001) < 1e-7 and h.load_usage()["free_calls"] == 1 and h.load_usage()["free_tokens"] == 250)

        # 8. usage_summary & usage_cmd --json contain no secrets
        buf, old_out = io.StringIO(), sys.stdout
        sys.stdout = buf
        try:
            h.usage_cmd(as_json=True)
        finally:
            sys.stdout = old_out
        raw_json = buf.getvalue()
        summary = json.loads(raw_json)
        check("usage --json schema valid and leak-free", summary["version"] == h.__version__ and summary["paid"]["budget_usd"] == 1.0 and "MY_PAID" in raw_json and '"paid_key"' not in raw_json and '"key"' not in raw_json)

        # 9. Budget cap blocks paid before hitting network, while free still works
        h.record_usage("paid", "gemini-3.5-flash", 1000000, 0, 1.50)
        g3 = h.Halcyon.__new__(h.Halcyon)
        g3.a, g3.api, g3.chain, g3.down, g3.calls, g3.tokens, g3.t_model, g3.cost = args(tier="paid"), dual, h.build_chain(args(tier="paid"), dual), {}, 0, 0, 0.0, 0.0
        g3.model = g3.chain[0]
        net_called = []
        orig_urlopen = h.urllib.request.urlopen
        h.urllib.request.urlopen = lambda *a, **kw: net_called.append(True)
        try:
            code = stop(g3.ask_models, "hi")
        finally:
            h.urllib.request.urlopen = orig_urlopen
        check("budget cap blocks paid with exit 2 and no network call", code == 2 and not net_called)

        g4 = h.Halcyon.__new__(h.Halcyon)
        g4.a, g4.api, g4.chain, g4.down, g4.calls, g4.tokens, g4.t_model, g4.cost = args(tier="free"), dual, h.build_chain(args(tier="free"), dual), {}, 0, 0, 0.0, 0.0
        g4.model = g4.chain[0]
        g4.request = slow_free
        check("--tier free still works after paid cap hit", len(g4.ask_models("hi")) == 1)

        # 10. Month rollover resets paid_usd
        with open(h.USAGE, "w", encoding="utf-8") as f:
            json.dump({"month": "2020-01", "paid_usd": 99.0, "paid_calls": 50, "paid_in": 1, "paid_out": 1, "free_calls": 5, "free_tokens": 100, "by_model": {}}, f)
        check("month rollover resets usage", h.paid_spent() == 0.0 and h.load_usage()["paid_calls"] == 0 and h.load_usage()["month"] == h.month_key())

        # 11. env_key strips quotes/spaces and rejects control characters
        os.environ["MY_FREE"] = '  "AQ.test_key_value_1234567890"  '
        check("env_key trims spaces and quotes", h.env_key("MY_FREE") == "AQ.test_key_value_1234567890")
        os.environ["MY_FREE"] = "\x16"
        check("env_key rejects control char", h.env_key("MY_FREE") == "")
finally:
    restore_env()

print("failed:", bad) if bad else print("routing and budget hold"); sys.exit(bool(bad))
