"""Cooperative, bounded action sequencing; one active batch per controller."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable


class ActionSequence:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state = threading.Lock()
        self._cancel: threading.Event | None = None

    def stop(self) -> bool:
        """Prevent later actions, without claiming to abort an in-flight OS call."""
        with self._state:
            if self._cancel is None:
                return False
            self._cancel.set()
            return True

    def run(
        self, actions: list[dict], handlers: dict[str, Callable], timeout: float = 120,
    ) -> dict:
        if not 0 < timeout <= 120 or not 1 <= len(actions) <= 50:
            raise ValueError("Batch requires 1-50 actions, timeout > 0 and <= 120s")
        if not self._lock.acquire(blocking=False):
            return {"success": False, "executed": 0, "error": "Another batch is active"}
        cancelled = threading.Event()
        with self._state:
            self._cancel = cancelled
        executed = 0
        deadline = time.monotonic() + timeout
        summary = []
        try:
            for action in actions:
                kind = action["action"]
                remaining = deadline - time.monotonic()
                if cancelled.is_set() or remaining <= 0:
                    return {"success": False, "executed": executed,
                            "error": "Batch cancelled or deadline reached"}
                if kind == "wait":
                    seconds = action["ms"] / 1000
                    if cancelled.wait(min(seconds, remaining)) or seconds >= remaining or time.monotonic() >= deadline:
                        return {"success": False, "executed": executed,
                                "error": "Batch cancelled or deadline reached"}
                else:
                    try:
                        handlers[kind](action)
                    except Exception as exc:
                        return {"success": False, "executed": executed,
                                "error": f"Action {kind} failed: {type(exc).__name__}"}
                executed += 1
                summary.append(kind)
                if cancelled.is_set() or time.monotonic() >= deadline:
                    return {"success": False, "executed": executed,
                            "error": "Batch cancelled or deadline reached"}
            return {"success": True, "executed": executed, "summary": ", ".join(summary)}
        finally:
            with self._state:
                self._cancel = None
            self._lock.release()
