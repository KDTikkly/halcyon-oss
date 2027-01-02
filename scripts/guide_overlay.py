#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lightweight Windows click-through Guide overlay (WS_EX_LAYERED | WS_EX_TRANSPARENT + WDA_EXCLUDEFROMCAPTURE)."""
import ctypes
import ctypes.wintypes as wintypes
import math
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

WIN = sys.platform == "win32"

# Win32 Extended Window Styles & Display Affinity flags
WS_POPUP = 0x80000000
WS_VISIBLE = 0x10000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
GUIDE_EX_STYLE = (
    WS_EX_LAYERED
    | WS_EX_TRANSPARENT
    | WS_EX_TOPMOST
    | WS_EX_TOOLWINDOW
    | WS_EX_NOACTIVATE
)

LWA_COLORKEY = 0x00000001
LWA_ALPHA = 0x00000002
WDA_EXCLUDEFROMCAPTURE = 0x00000011

WM_DESTROY = 0x0002
WM_PAINT = 0x000F
WM_CLOSE = 0x0010
WM_TIMER = 0x0113

SM_CXSCREEN = 0
SM_CYSCREEN = 1
PS_SOLID = 0
NULL_BRUSH = 5
TRANSPARENT_BK = 1


def hex_to_colorref(color_hex: str) -> int:
    """Convert '#RRGGBB' to Win32 COLORREF (0x00BBGGRR)."""
    s = str(color_hex or "#06b6d4").strip().lstrip("#")
    if len(s) != 6:
        s = "06b6d4"
    r = int(s[0:2], 16)
    g = int(s[2:4], 16)
    b = int(s[4:6], 16)
    return (b << 16) | (g << 8) | r


@dataclass
class Annotation:
    """A single visual highlight annotation for Guide mode."""

    kind: str  # "rect" | "circle" | "arrow" | "label"
    x: float
    y: float
    w: float = 0.0
    h: float = 0.0
    x2: float = 0.0
    y2: float = 0.0
    text: str = ""
    color: str = "#06b6d4"
    thickness: int = 3
    normalized: bool = False  # True when coordinates are in 0..1000 space


@dataclass
class MappedAnnotation:
    kind: str
    x: int
    y: int
    w: int
    h: int
    x2: int
    y2: int
    text: str
    color: str
    thickness: int


def map_annotation(
    ann: Annotation,
    screen_w: int = 1920,
    screen_h: int = 1080,
    window_rect: Optional[Tuple[int, int, int, int]] = None,
) -> MappedAnnotation:
    """Map pixel or 0..1000 normalized coordinates (optionally window-relative) to screen pixels."""
    if window_rect is not None:
        ox, oy, rw, rh = window_rect
    else:
        ox, oy, rw, rh = 0, 0, screen_w, screen_h

    if ann.normalized:
        px = int(round(ox + (ann.x / 1000.0) * rw))
        py = int(round(oy + (ann.y / 1000.0) * rh))
        pw = int(round((ann.w / 1000.0) * rw))
        ph = int(round((ann.h / 1000.0) * rh))
        px2 = int(round(ox + (ann.x2 / 1000.0) * rw)) if ann.x2 else px
        py2 = int(round(oy + (ann.y2 / 1000.0) * rh)) if ann.y2 else py
    else:
        px = int(round(ox + ann.x))
        py = int(round(oy + ann.y))
        pw = int(round(ann.w))
        ph = int(round(ann.h))
        px2 = int(round(ox + ann.x2)) if ann.x2 else px
        py2 = int(round(oy + ann.y2)) if ann.y2 else py

    px = max(0, min(screen_w, px))
    py = max(0, min(screen_h, py))
    px2 = max(0, min(screen_w, px2))
    py2 = max(0, min(screen_h, py2))
    return MappedAnnotation(
        kind=ann.kind,
        x=px,
        y=py,
        w=max(0, pw),
        h=max(0, ph),
        x2=px2,
        y2=py2,
        text=ann.text,
        color=ann.color,
        thickness=max(1, int(ann.thickness)),
    )


class OverlayBackend:
    """Abstract Win32 overlay backend (real Win32 or mockable headless backend for tests)."""

    def create_window(
        self,
        ex_style: int,
        width: int,
        height: int,
        annotations: Sequence[MappedAnnotation],
        ttl_ms: int,
    ) -> Dict[str, Any]:
        raise NotImplementedError

    def destroy_window(self, handle: Any) -> bool:
        raise NotImplementedError


class MockOverlayBackend(OverlayBackend):
    """Deterministic headless backend recording Win32 flags, affinity, coordinates, and auto-destroy."""

    def __init__(self):
        self.created: List[Dict[str, Any]] = []
        self.destroyed: List[int] = []
        self._next_hwnd = 1000

    def create_window(
        self,
        ex_style: int,
        width: int,
        height: int,
        annotations: Sequence[MappedAnnotation],
        ttl_ms: int,
    ) -> Dict[str, Any]:
        self._next_hwnd += 1
        hwnd = self._next_hwnd
        record = {
            "hwnd": hwnd,
            "ex_style": ex_style,
            "layered": bool(ex_style & WS_EX_LAYERED),
            "transparent": bool(ex_style & WS_EX_TRANSPARENT),
            "topmost": bool(ex_style & WS_EX_TOPMOST),
            "display_affinity": WDA_EXCLUDEFROMCAPTURE,
            "excluded_from_capture": True,
            "width": width,
            "height": height,
            "annotations": list(annotations),
            "ttl_ms": ttl_ms,
            "alive": True,
        }
        self.created.append(record)
        return record

    def destroy_window(self, handle: Any) -> bool:
        hwnd = handle["hwnd"] if isinstance(handle, dict) else int(handle)
        for rec in self.created:
            if rec["hwnd"] == hwnd and rec["alive"]:
                rec["alive"] = False
                self.destroyed.append(hwnd)
                return True
        return False


class Win32OverlayBackend(OverlayBackend):
    """Native Windows layered click-through GDI overlay with WDA_EXCLUDEFROMCAPTURE."""

    def __init__(self):
        self._handles: Dict[int, threading.Thread] = {}

    def create_window(
        self,
        ex_style: int,
        width: int,
        height: int,
        annotations: Sequence[MappedAnnotation],
        ttl_ms: int,
    ) -> Dict[str, Any]:
        if not WIN:
            raise RuntimeError("Win32OverlayBackend requires Windows")

        ready = threading.Event()
        state: Dict[str, Any] = {
            "hwnd": 0,
            "ex_style": ex_style,
            "layered": bool(ex_style & WS_EX_LAYERED),
            "transparent": bool(ex_style & WS_EX_TRANSPARENT),
            "topmost": bool(ex_style & WS_EX_TOPMOST),
            "display_affinity": WDA_EXCLUDEFROMCAPTURE,
            "excluded_from_capture": False,
            "width": width,
            "height": height,
            "annotations": list(annotations),
            "ttl_ms": ttl_ms,
            "alive": False,
        }

        def _run():
            user32 = ctypes.windll.user32
            gdi32 = ctypes.windll.gdi32
            kernel32 = ctypes.windll.kernel32
            hinst = kernel32.GetModuleHandleW(None)
            cls_name = f"AlcedraGuideOverlay_{time.perf_counter_ns()}"
            colorkey = 0x00FF00FF  # Magenta transparency key

            WNDPROC = ctypes.WINFUNCTYPE(
                ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
            )

            class WNDCLASSEXW(ctypes.Structure):
                _fields_ = [
                    ("cbSize", wintypes.UINT),
                    ("style", wintypes.UINT),
                    ("lpfnWndProc", WNDPROC),
                    ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int),
                    ("hInstance", wintypes.HINSTANCE),
                    ("hIcon", wintypes.HICON),
                    ("hCursor", wintypes.HANDLE),
                    ("hbrBackground", wintypes.HBRUSH),
                    ("lpszMenuName", wintypes.LPCWSTR),
                    ("lpszClassName", wintypes.LPCWSTR),
                    ("hIconSm", wintypes.HICON),
                ]

            class PAINTSTRUCT(ctypes.Structure):
                _fields_ = [
                    ("hdc", wintypes.HDC),
                    ("fErase", wintypes.BOOL),
                    ("rcPaint", wintypes.RECT),
                    ("fRestore", wintypes.BOOL),
                    ("fIncUpdate", wintypes.BOOL),
                    ("rgbReserved", ctypes.c_byte * 32),
                ]

            bg_brush = gdi32.CreateSolidBrush(colorkey)

            def _paint(hwnd):
                ps = PAINTSTRUCT()
                hdc = user32.BeginPaint(hwnd, ctypes.byref(ps))
                rect = wintypes.RECT(0, 0, width, height)
                user32.FillRect(hdc, ctypes.byref(rect), bg_brush)
                gdi32.SetBkMode(hdc, TRANSPARENT_BK)
                null_brush = gdi32.GetStockObject(NULL_BRUSH)
                gdi32.SelectObject(hdc, null_brush)
                for ann in annotations:
                    cref = hex_to_colorref(ann.color)
                    pen = gdi32.CreatePen(PS_SOLID, ann.thickness, cref)
                    old_pen = gdi32.SelectObject(hdc, pen)
                    if ann.kind == "rect":
                        gdi32.Rectangle(hdc, ann.x, ann.y, ann.x + ann.w, ann.y + ann.h)
                    elif ann.kind == "circle":
                        r = max(ann.w, ann.h, 20) // 2
                        gdi32.Ellipse(hdc, ann.x - r, ann.y - r, ann.x + r, ann.y + r)
                    elif ann.kind == "arrow":
                        gdi32.MoveToEx(hdc, ann.x, ann.y, None)
                        gdi32.LineTo(hdc, ann.x2, ann.y2)
                        ang = math.atan2(ann.y2 - ann.y, ann.x2 - ann.x)
                        for delta in (2.6, -2.6):
                            ax = int(ann.x2 + 12 * math.cos(ang + delta))
                            ay = int(ann.y2 + 12 * math.sin(ang + delta))
                            gdi32.MoveToEx(hdc, ann.x2, ann.y2, None)
                            gdi32.LineTo(hdc, ax, ay)
                    if ann.text:
                        gdi32.SetTextColor(hdc, cref)
                        tr = wintypes.RECT(ann.x, max(0, ann.y - 24), min(width, ann.x + 360), ann.y + 24)
                        user32.DrawTextW(hdc, ann.text, -1, ctypes.byref(tr), 0)
                    gdi32.SelectObject(hdc, old_pen)
                    gdi32.DeleteObject(pen)
                user32.EndPaint(hwnd, ctypes.byref(ps))

            def _wndproc(hwnd, msg, wparam, lparam):
                if msg == WM_PAINT:
                    _paint(hwnd)
                    return 0
                if msg == WM_TIMER:
                    user32.DestroyWindow(hwnd)
                    return 0
                if msg == WM_DESTROY:
                    user32.PostQuitMessage(0)
                    return 0
                return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

            wndproc = WNDPROC(_wndproc)
            wc = WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
            wc.lpfnWndProc = wndproc
            wc.hInstance = hinst
            wc.hbrBackground = bg_brush
            wc.lpszClassName = cls_name
            user32.RegisterClassExW(ctypes.byref(wc))

            hwnd = user32.CreateWindowExW(
                ex_style, cls_name, "Alcedra Guide Overlay",
                WS_POPUP | WS_VISIBLE,
                0, 0, width, height, None, None, hinst, None,
            )
            state["hwnd"] = int(hwnd or 0)
            if hwnd:
                user32.SetLayeredWindowAttributes(hwnd, colorkey, 255, LWA_COLORKEY)
                ok_aff = bool(user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE))
                state["excluded_from_capture"] = ok_aff
                state["alive"] = True
                if ttl_ms > 0:
                    user32.SetTimer(hwnd, 1, int(ttl_ms), None)
            ready.set()

            msg = wintypes.MSG()
            while hwnd and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))

            state["alive"] = False
            gdi32.DeleteObject(bg_brush)
            user32.UnregisterClassW(cls_name, hinst)

        t = threading.Thread(target=_run, name="alcedra-guide-overlay", daemon=True)
        t.start()
        ready.wait(timeout=1.5)
        if state["hwnd"]:
            self._handles[state["hwnd"]] = t
        return state

    def destroy_window(self, handle: Any) -> bool:
        hwnd = handle["hwnd"] if isinstance(handle, dict) else int(handle)
        if not hwnd or not WIN:
            return False
        ctypes.windll.user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        t = self._handles.pop(hwnd, None)
        if t and t.is_alive():
            t.join(timeout=1.0)
        return True


class GuideOverlay:
    """High-level Guide overlay manager supporting coordinate mapping, click-through, capture exclusion, and auto-destroy."""

    def __init__(
        self,
        backend: Optional[OverlayBackend] = None,
        screen_size: Optional[Tuple[int, int]] = None,
    ):
        self.backend = backend or (Win32OverlayBackend() if WIN else MockOverlayBackend())
        if screen_size is not None:
            self.screen_w, self.screen_h = int(screen_size[0]), int(screen_size[1])
        elif WIN:
            self.screen_w = int(ctypes.windll.user32.GetSystemMetrics(SM_CXSCREEN) or 1920)
            self.screen_h = int(ctypes.windll.user32.GetSystemMetrics(SM_CYSCREEN) or 1080)
        else:
            self.screen_w, self.screen_h = 1920, 1080
        self._active_handle: Optional[Dict[str, Any]] = None
        self._timer: Optional[threading.Timer] = None

    def show(
        self,
        annotations: Sequence[Annotation],
        ttl_ms: int = 3500,
        window_rect: Optional[Tuple[int, int, int, int]] = None,
    ) -> Dict[str, Any]:
        """Render annotations on a click-through, capture-excluded overlay and schedule auto-destroy."""
        self.close()
        mapped = [
            map_annotation(a, self.screen_w, self.screen_h, window_rect=window_rect)
            for a in annotations
        ]
        handle = self.backend.create_window(
            ex_style=GUIDE_EX_STYLE,
            width=self.screen_w,
            height=self.screen_h,
            annotations=mapped,
            ttl_ms=ttl_ms,
        )
        self._active_handle = handle
        if ttl_ms > 0 and isinstance(self.backend, MockOverlayBackend):
            self._timer = threading.Timer(ttl_ms / 1000.0, self.close)
            self._timer.daemon = True
            self._timer.start()
        return handle

    def close(self) -> bool:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self._active_handle is not None:
            h = self._active_handle
            self._active_handle = None
            return self.backend.destroy_window(h)
        return False
