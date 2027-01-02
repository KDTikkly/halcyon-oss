#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Four-state low-memory resident voice daemon and async duplex event bus for Alcedra."""
import asyncio
import importlib.util
import inspect
import os
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

try:
    from safety_gate import CancellationToken
except ImportError:
    from .safety_gate import CancellationToken

DEFAULT_WAKEWORDS = ("hey alcedra", "alcedra", "你好翠鸟", "小翠")
BARGE_IN_WORDS = ("停", "停止", "别动", "取消", "stop", "halt", "cancel")


class AgentState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    EXECUTING = "executing"


@dataclass
class BusEvent:
    topic: str
    payload: Dict[str, Any] = field(default_factory=dict)
    ts: float = field(default_factory=time.time)


class AsyncEventBus:
    """Lightweight async/sync pub-sub event bus decoupling audio, planner, and executor."""

    def __init__(self):
        self._lock = threading.Lock()
        self._subs: Dict[str, List[Callable[[BusEvent], Any]]] = {}
        self.history: List[BusEvent] = []

    def subscribe(self, topic: str, handler: Callable[[BusEvent], Any]) -> None:
        with self._lock:
            self._subs.setdefault(topic, []).append(handler)

    def publish_sync(self, topic: str, payload: Optional[Dict[str, Any]] = None) -> BusEvent:
        ev = BusEvent(topic=topic, payload=dict(payload or {}))
        with self._lock:
            self.history.append(ev)
            handlers = list(self._subs.get(topic, ())) + list(self._subs.get("*", ()))
        for fn in handlers:
            try:
                res = fn(ev)
                if inspect.iscoroutine(res):
                    try:
                        loop = asyncio.get_running_loop()
                        loop.create_task(res)
                    except RuntimeError:
                        asyncio.run(res)
            except Exception:
                pass
        return ev

    async def publish(self, topic: str, payload: Optional[Dict[str, Any]] = None) -> BusEvent:
        ev = BusEvent(topic=topic, payload=dict(payload or {}))
        with self._lock:
            self.history.append(ev)
            handlers = list(self._subs.get(topic, ())) + list(self._subs.get("*", ()))
        for fn in handlers:
            try:
                res = fn(ev)
                if inspect.isawaitable(res):
                    await res
            except Exception:
                pass
        return ev


class WasapiLoopbackAEC:
    """Extension point for Windows WASAPI Loopback Acoustic Echo Cancellation (AEC)."""

    def __init__(self, enabled: bool = True, sample_rate: int = 16000):
        self.enabled = enabled
        self.sample_rate = sample_rate
        self.frames_processed = 0

    @staticmethod
    def available() -> bool:
        return os.name == "nt"

    def process_frame(
        self,
        mic_frame: Sequence[float],
        loopback_frame: Optional[Sequence[float]] = None,
    ) -> List[float]:
        """Subtract scaled loopback reference from mic signal (placeholder DSP hook)."""
        self.frames_processed += 1
        if not self.enabled or not loopback_frame:
            return list(mic_frame)
        out: List[float] = []
        n = min(len(mic_frame), len(loopback_frame))
        for i in range(n):
            out.append(float(mic_frame[i]) - 0.5 * float(loopback_frame[i]))
        if len(mic_frame) > n:
            out.extend(float(x) for x in mic_frame[n:])
        return out


class SileroVADWakeword:
    """Resident ultra-lightweight VAD + wakeword detector kept in Idle state (zero cloud calls)."""

    def __init__(
        self,
        wakewords: Sequence[str] = DEFAULT_WAKEWORDS,
        vad_threshold: float = 0.35,
    ):
        self.wakewords = tuple(w.strip().lower() for w in wakewords if w and w.strip())
        self.vad_threshold = float(vad_threshold)
        self.frames_checked = 0

    @staticmethod
    def onnx_runtime_available() -> bool:
        return importlib.util.find_spec("onnxruntime") is not None

    def is_speech(self, rms_energy: float) -> bool:
        self.frames_checked += 1
        return float(rms_energy) >= self.vad_threshold

    def matches_wakeword(self, phrase: str) -> bool:
        norm = str(phrase or "").strip().lower()
        return any(w in norm for w in self.wakewords)


class LazyOnnxSTT:
    """Lazy-loaded local quantized ONNX STT (Sherpa-ONNX / SenseVoice-ONNX) with idle auto-unload."""

    def __init__(
        self,
        backend_name: str = "sherpa-onnx",
        model_path: str = "",
        idle_timeout_sec: float = 45.0,
        loader: Optional[Callable[[], Any]] = None,
    ):
        self.backend_name = backend_name
        self.model_path = model_path
        self.idle_timeout_sec = float(idle_timeout_sec)
        self._loader = loader
        self._session: Any = None
        self.load_count = 0
        self.unload_count = 0
        self.last_used: Optional[float] = None

    @property
    def is_loaded(self) -> bool:
        return self._session is not None

    def load(self, now: Optional[float] = None) -> None:
        if self._session is None:
            if self._loader is not None:
                self._session = self._loader()
            else:
                self._session = {
                    "backend": self.backend_name,
                    "model_path": self.model_path,
                    "quantized": True,
                }
            self.load_count += 1
        self.last_used = time.monotonic() if now is None else float(now)

    def transcribe(self, audio_or_text: Any, now: Optional[float] = None) -> str:
        self.load(now=now)
        if isinstance(audio_or_text, str):
            return audio_or_text.strip()
        if isinstance(audio_or_text, dict) and "text" in audio_or_text:
            return str(audio_or_text["text"]).strip()
        return ""

    def unload(self) -> bool:
        if self._session is not None:
            self._session = None
            self.unload_count += 1
            return True
        return False

    def maybe_unload(self, now: Optional[float] = None) -> bool:
        if self._session is None or self.last_used is None:
            return False
        cur = time.monotonic() if now is None else float(now)
        if (cur - self.last_used) >= self.idle_timeout_sec:
            return self.unload()
        return False


class LazyOnnxTTS:
    """Lazy-loaded lightweight local TTS (Kokoro / pre-cached short feedback) with barge-in support."""

    PRE_CACHED_CLIPS = {
        "listening": "我在听。",
        "done": "已完成。",
        "stopped": "已停止。",
        "approval": "请确认高危操作。",
    }

    def __init__(
        self,
        backend_name: str = "kokoro-onnx",
        idle_timeout_sec: float = 60.0,
        loader: Optional[Callable[[], Any]] = None,
    ):
        self.backend_name = backend_name
        self.idle_timeout_sec = float(idle_timeout_sec)
        self._loader = loader
        self._session: Any = None
        self.load_count = 0
        self.unload_count = 0
        self.last_used: Optional[float] = None
        self.spoken: List[str] = []

    @property
    def is_loaded(self) -> bool:
        return self._session is not None

    def load(self, now: Optional[float] = None) -> None:
        if self._session is None:
            if self._loader is not None:
                self._session = self._loader()
            else:
                self._session = {"backend": self.backend_name, "quantized": True}
            self.load_count += 1
        self.last_used = time.monotonic() if now is None else float(now)

    def speak(
        self,
        text: str,
        token: Optional[CancellationToken] = None,
        now: Optional[float] = None,
    ) -> bool:
        if token is not None and token.is_cancelled:
            return False
        if text in self.PRE_CACHED_CLIPS:
            self.spoken.append(self.PRE_CACHED_CLIPS[text])
            return True
        self.load(now=now)
        if token is not None and token.is_cancelled:
            return False
        self.spoken.append(str(text))
        return True

    def unload(self) -> bool:
        if self._session is not None:
            self._session = None
            self.unload_count += 1
            return True
        return False

    def maybe_unload(self, now: Optional[float] = None) -> bool:
        if self._session is None or self.last_used is None:
            return False
        cur = time.monotonic() if now is None else float(now)
        if (cur - self.last_used) >= self.idle_timeout_sec:
            return self.unload()
        return False


class VoiceDaemon:
    """Four-state low-memory daemon (Idle -> Listening -> Thinking -> Executing) with barge-in."""

    def __init__(
        self,
        bus: Optional[AsyncEventBus] = None,
        token: Optional[CancellationToken] = None,
        vad: Optional[SileroVADWakeword] = None,
        stt: Optional[LazyOnnxSTT] = None,
        tts: Optional[LazyOnnxTTS] = None,
        aec: Optional[WasapiLoopbackAEC] = None,
        hot_window_sec: float = 20.0,
    ):
        self.bus = bus or AsyncEventBus()
        self.token = token or CancellationToken()
        self.vad = vad or SileroVADWakeword()
        self.stt = stt or LazyOnnxSTT()
        self.tts = tts or LazyOnnxTTS()
        self.aec = aec or WasapiLoopbackAEC()
        self.hot_window_sec = max(15.0, min(30.0, float(hot_window_sec)))
        self.state = AgentState.IDLE
        self.state_history: List[AgentState] = [AgentState.IDLE]
        self.muted = False
        self.cloud_calls = 0
        self.hot_until: float = 0.0

    def _transition(self, new_state: AgentState, reason: str = "") -> None:
        if self.state != new_state:
            prev = self.state
            self.state = new_state
            self.state_history.append(new_state)
            self.bus.publish_sync(
                "state.changed",
                {"from": prev.value, "to": new_state.value, "reason": reason},
            )

    def set_muted(self, muted: bool) -> None:
        self.muted = bool(muted)
        self.bus.publish_sync("audio.mute", {"muted": self.muted})

    def in_hot_window(self, now: Optional[float] = None) -> bool:
        cur = time.monotonic() if now is None else float(now)
        return cur <= self.hot_until

    def process_idle_frame(
        self,
        rms_energy: float,
        wake_phrase: str = "",
        now: Optional[float] = None,
    ) -> bool:
        """Process audio in Idle state. Strictly zero cloud calls and zero STT/TTS loading."""
        if self.muted or self.state != AgentState.IDLE:
            return False
        if not self.vad.is_speech(rms_energy):
            return False
        if self.in_hot_window(now=now) or self.vad.matches_wakeword(wake_phrase):
            self._transition(AgentState.LISTENING, reason="wakeword_or_hot_window")
            self.bus.publish_sync("audio.wake", {"phrase": wake_phrase})
            return True
        return False

    def handle_barge_in(self, spoken_text: str) -> bool:
        """Interrupt active Thinking/Executing/TTS immediately when user says '停' / 'stop'."""
        norm = str(spoken_text or "").strip().lower()
        if any(w in norm for w in BARGE_IN_WORDS):
            self.token.cancel(reason=f"voice_barge_in:{norm}")
            self.bus.publish_sync("voice.barge_in", {"text": spoken_text})
            self._transition(AgentState.IDLE, reason="barge_in")
            return True
        return False

    def run_turn(
        self,
        audio_input: Any,
        planner_fn: Optional[Callable[[str], Any]] = None,
        executor_fn: Optional[Callable[[Any, CancellationToken], Any]] = None,
        speak_result: bool = True,
        now: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Run Listening -> Thinking -> Executing -> Idle cycle with lazy STT/TTS and hot window."""
        if self.muted:
            return {"ok": False, "state": self.state.value, "reason": "muted"}
        cur = time.monotonic() if now is None else float(now)
        self.token.reset()
        self._transition(AgentState.LISTENING, reason="turn_start")

        transcript = self.stt.transcribe(audio_input, now=cur)
        self.bus.publish_sync("stt.transcript", {"text": transcript})
        if not transcript:
            self._transition(AgentState.IDLE, reason="empty_transcript")
            return {"ok": False, "state": self.state.value, "reason": "empty_transcript"}
        if any(w in transcript.lower() for w in BARGE_IN_WORDS):
            self.handle_barge_in(transcript)
            return {"ok": False, "state": self.state.value, "reason": "barge_in"}

        self._transition(AgentState.THINKING, reason="plan")
        plan = None
        if planner_fn is not None:
            self.cloud_calls += 1
            plan = planner_fn(transcript)
            self.bus.publish_sync("planner.plan", {"transcript": transcript, "plan": plan})
        if self.token.is_cancelled:
            self._transition(AgentState.IDLE, reason="cancelled_in_thinking")
            return {"ok": False, "state": self.state.value, "reason": self.token.reason}

        self._transition(AgentState.EXECUTING, reason="execute")
        exec_result = None
        if executor_fn is not None:
            exec_result = executor_fn(plan, self.token)
            self.bus.publish_sync("executor.result", {"result": exec_result})
        if speak_result and not self.token.is_cancelled:
            self.tts.speak(
                str(exec_result) if isinstance(exec_result, str) and exec_result else "done",
                token=self.token,
                now=cur,
            )

        self.hot_until = cur + self.hot_window_sec
        self._transition(AgentState.IDLE, reason="turn_complete")
        return {
            "ok": not self.token.is_cancelled,
            "state": self.state.value,
            "transcript": transcript,
            "plan": plan,
            "result": exec_result,
            "hot_until": self.hot_until,
        }

    def tick_idle_gc(self, now: Optional[float] = None) -> Dict[str, bool]:
        """Release lazy STT/TTS models when idle timeout elapses."""
        if self.state != AgentState.IDLE:
            return {"stt_unloaded": False, "tts_unloaded": False}
        return {
            "stt_unloaded": self.stt.maybe_unload(now=now),
            "tts_unloaded": self.tts.maybe_unload(now=now),
        }
