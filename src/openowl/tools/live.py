"""Bounded, on-demand live desktop observation for MCP clients."""

from __future__ import annotations

import asyncio
import base64
import json
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Frame:
    sequence: int
    captured_at: float
    capture_ms: float
    shot: dict


class LiveFrames:
    """One leased producer; latest frame only, never a recording or queue."""

    def __init__(self, capture: Callable[[], dict]) -> None:
        self._capture = capture
        self._condition = threading.Condition()
        self._thread: threading.Thread | None = None
        self._lease: str | None = None
        self._frame: Frame | None = None
        self._error: str | None = None
        self._expires = 0.0
        self._stop = threading.Event()

    def start(self, fps: int = 8, duration_seconds: int = 60) -> str:
        if not 1 <= fps <= 15 or not 1 <= duration_seconds <= 300:
            raise ValueError("fps must be 1-15 and duration_seconds 1-300")
        with self._condition:
            if self._thread is not None and self._thread.is_alive():
                raise RuntimeError("An observation producer is already active or stopping")
            self._lease = secrets.token_urlsafe(24)
            self._frame = None
            self._error = None
            self._expires = time.monotonic() + duration_seconds
            self._stop.clear()
            self._thread = threading.Thread(
                target=self._produce, args=(fps,), daemon=True, name="open-eyes-live"
            )
            self._thread.start()
            return self._lease

    def _produce(self, fps: int) -> None:
        sequence = 0
        try:
            while not self._stop.is_set() and time.monotonic() < self._expires:
                started = time.monotonic()
                shot = self._capture()
                ended = time.monotonic()
                with self._condition:
                    if self._stop.is_set() or ended >= self._expires:
                        break
                    sequence += 1
                    self._frame = Frame(sequence, ended, (ended - started) * 1000, shot)
                    self._condition.notify_all()
                self._stop.wait(max(0, min(1 / fps - (ended - started), self._expires - ended)))
        except Exception as exc:
            with self._condition:
                self._error = type(exc).__name__
        finally:
            with self._condition:
                self._frame = None
                self._stop.set()
                self._condition.notify_all()

    def _check_lease(self, lease: str) -> None:
        if not self._lease or not secrets.compare_digest(self._lease, lease):
            raise PermissionError("Invalid observation lease")

    def next(self, lease: str, after_sequence: int = 0, timeout_ms: int = 1000) -> Frame | None:
        if after_sequence < 0 or not 0 <= timeout_ms <= 5000:
            raise ValueError("after_sequence must be nonnegative; timeout_ms must be 0-5000")
        deadline = time.monotonic() + timeout_ms / 1000
        with self._condition:
            while True:
                self._check_lease(lease)
                if self._error:
                    raise RuntimeError(f"Screen capture failed: {self._error}")
                if self._stop.is_set() or time.monotonic() >= self._expires:
                    return None
                if self._frame is not None and self._frame.sequence > after_sequence:
                    return self._frame
                remaining = min(deadline, self._expires) - time.monotonic()
                if remaining <= 0:
                    return None
                self._condition.wait(remaining)

    def stop(self, lease: str) -> None:
        with self._condition:
            self._check_lease(lease)
            self._stop.set()
            self._frame = None
            self._condition.notify_all()


def register(server) -> int:
    from mcp.server.fastmcp import Image as McpImage

    from openowl.tools.screenshot import capture_screenshot

    live = LiveFrames(lambda: capture_screenshot(monitor_index=1, persist=False))

    @server.tool()
    def live_start(fps: int = 8, duration_seconds: int = 60) -> dict:
        """Start a time-limited primary-monitor observation loop; no disk recording.

        Use live_frame with the returned lease. Stop when no longer observing.
        """
        lease = live.start(fps, duration_seconds)
        return {"lease": lease, "fps_target": fps, "duration_seconds": duration_seconds}

    @server.tool()
    async def live_frame(lease: str, after_sequence: int = 0, timeout_ms: int = 1000) -> list:
        """Fetch the newest frame after a sequence number, dropping intermediate frames.

        This is a pull-based feed, not streaming model inference. Frame coordinates
        are observational; take a normal screenshot or use accessibility before clicking.
        """
        frame = await asyncio.to_thread(live.next, lease, after_sequence, timeout_ms)
        if frame is None:
            return ["No newer frame (expired, stopped, or timed out)."]
        shot = frame.shot
        metadata = {
            "sequence": frame.sequence,
            "capture_ms": round(frame.capture_ms, 2),
            "age_ms": round((time.monotonic() - frame.captured_at) * 1000, 2),
            "width": shot["width"], "height": shot["height"],
            "original_width": shot["original_width"], "original_height": shot["original_height"],
        }
        return [McpImage(data=base64.b64decode(shot["image"]), format="jpeg"), json.dumps(metadata)]

    @server.tool()
    def live_stop(lease: str) -> str:
        """Revoke the observation lease and discard the latest frame."""
        live.stop(lease)
        return "Observation stopped; no more frames will be published."

    return 3
