#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Backward-compatibility shim for legacy `halcyon` imports and CLI invocations.

Alcedra v1.0.0-beta supersedes Halcyon. Importing or invoking `halcyon` delegates
directly to `alcedra` so existing alpha scripts and regression tests keep working.
"""
import sys

try:
    import alcedra as _alcedra
except ImportError:
    from . import alcedra as _alcedra

# Make `import halcyon` alias the live `alcedra` module object so monkeypatching
# module globals (CONFIG, USAGE, STATE, HALT, STEER, etc.) in tests works identically.
sys.modules[__name__] = _alcedra

if __name__ == "__main__":
    _alcedra._warn_legacy_once(
        "cli:halcyon",
        "命令 `halcyon` 已正式更名为 `alcedra`（v1.0.0-beta），当前已自动兼容转发。",
    )
    _alcedra.main()
