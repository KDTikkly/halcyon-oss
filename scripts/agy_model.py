#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-dependency Antigravity CLI (`agy`) cheap-model backend for Alcedra (no Ollama required)."""
import json
import os
import re
import shutil
import subprocess
import tempfile

DEFAULT_MODEL = "gemini-helium-low"
DEFAULT_EFFORT = "low"
CHEAP_MODELS = (
    "gemini-helium-low",
    "gemini-4-hydrogen-low",
    "gemini-helium-medium",
    "gemini-4-neon-low",
)
HIDE = {"creationflags": 0x08000000} if os.name == "nt" else {}


def available():
    """Return True when the local `agy` CLI binary is discoverable on PATH."""
    return bool(shutil.which("agy"))


def extract_envelope(stdout_text):
    """Parse the trailing JSON envelope emitted by `agy --output-format json`."""
    lines = [line.strip() for line in (stdout_text or "").splitlines() if line.strip()]
    for line in reversed(lines):
        if line.startswith("{") and line.endswith("}"):
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    return obj
            except ValueError:
                continue
    raw = (stdout_text or "").strip()
    if raw:
        idx = raw.rfind("{")
        while idx != -1:
            try:
                obj = json.loads(raw[idx:])
                if isinstance(obj, dict):
                    return obj
            except ValueError:
                pass
            idx = raw.rfind("{", 0, idx)
    raise ValueError("invalid JSON envelope from agy CLI")


def extract_json_payload(text):
    """Parse a JSON object from model text, tolerating ```json code fences."""
    if isinstance(text, dict):
        return text
    raw = (text or "").strip()
    if not raw:
        raise ValueError("empty response from agy CLI")
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            return obj
    except ValueError:
        pass
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.S | re.I)
    if fence:
        obj = json.loads(fence.group(1))
        if isinstance(obj, dict):
            return obj
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end > start:
        obj = json.loads(raw[start:end + 1])
        if isinstance(obj, dict):
            return obj
    raise ValueError("response did not contain a JSON object")


class AgyModel:
    """Bounded single-turn planner using local `agy --print` with a cheap Gemini model."""

    def __init__(self, settings=None):
        cfg = settings if isinstance(settings, dict) else {}
        self.model = str(cfg.get("model") or DEFAULT_MODEL).strip() or DEFAULT_MODEL
        self.effort = str(cfg.get("effort") or DEFAULT_EFFORT).strip() or DEFAULT_EFFORT
        self.timeout = max(15, min(180, int(cfg.get("timeout") or 60)))
        self.calls = 0
        self.tokens = 0
        self.last_tokens = 0

    def plan(self, system, user, schema):
        exe = shutil.which("agy")
        if not exe:
            raise OSError("agy CLI unavailable")
        if len(user) > 22000:
            raise ValueError("screen too long for agy planner; narrow the task with look --find")
        prompt = (
            f"{system}\n"
            'Return ONLY a valid JSON object matching the schema with a "steps" array; '
            "do not call external tools, edit files, or add prose. "
            'For a final answer use {"steps":[{"do":"done","text":"..."}]}.\n\n'
            f"{user}"
        )
        schema_path = ""
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".json", encoding="utf-8", delete=False
            ) as tmp:
                json.dump(schema, tmp, ensure_ascii=False)
                schema_path = tmp.name
            proc = subprocess.run(
                [
                    exe,
                    "--model",
                    self.model,
                    "--effort",
                    self.effort,
                    "--disable-slash-commands",
                    "--print-timeout",
                    f"{self.timeout}s",
                    "--output-format",
                    "json",
                    "--json-schema",
                    schema_path,
                    "--print",
                    prompt,
                ],
                cwd=tempfile.gettempdir(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=self.timeout + 15,
                encoding="utf-8",
                errors="replace",
                **HIDE,
            )
        finally:
            if schema_path:
                try:
                    os.remove(schema_path)
                except OSError:
                    pass
        if proc.returncode != 0:
            detail = ((proc.stderr or proc.stdout or "").strip())[:240]
            raise OSError(f"agy exited {proc.returncode}: {detail}")
        env = extract_envelope(proc.stdout)
        status = env.get("status")
        if status not in (None, "SUCCESS"):
            raise OSError(f"agy status {status}")
        usage = env.get("usage") if isinstance(env.get("usage"), dict) else {}
        tok = int(usage.get("total_tokens") or 0)
        self.calls += 1
        self.last_tokens = tok
        self.tokens += tok
        return extract_json_payload(env.get("response", ""))
