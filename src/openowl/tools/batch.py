"""Bounded, cancellable desktop batches with one final observation."""

from __future__ import annotations

import asyncio
import base64
import math

from openowl.tools.action_sequence import ActionSequence
from openowl.tools.input_tools import do_click, do_paste_text, do_scroll, do_send_keys, do_type_text

_CONTROLLER = ActionSequence()

_ACTION_HANDLERS = {
    "click": lambda a: do_click(a["x"], a["y"], button=a.get("button", "left"),
                               clicks=a.get("clicks", 1)),
    "type": lambda a: do_type_text(a["text"], interval=a.get("interval", 0.02)),
    "paste": lambda a: do_paste_text(a["text"]),
    "keys": lambda a: do_send_keys(a["keys"]),
    "scroll": lambda a: do_scroll(a["x"], a["y"], a["direction"],
                                  amount=a.get("amount"), pages=a.get("pages")),
    "wait": None,
}


def _validate(actions: list[dict]) -> None:
    if not 1 <= len(actions) <= 50:
        raise ValueError("Batch requires 1-50 actions")
    for i, a in enumerate(actions):
        if not isinstance(a, dict) or a.get("action") not in _ACTION_HANDLERS:
            raise ValueError(f"Invalid action at index {i}")
        kind = a["action"]
        if kind in ("click", "scroll"):
            if any(type(a.get(k)) is not int for k in ("x", "y")):
                raise ValueError(f"Integer coordinates required at index {i}")
        if kind == "click":
            if (a.get("button", "left") not in ("left", "middle", "right")
                    or type(a.get("clicks", 1)) is not int or not 1 <= a.get("clicks", 1) <= 3):
                raise ValueError(f"Invalid click at index {i}")
        if kind == "scroll":
            if a.get("direction") not in ("up", "down", "left", "right"):
                raise ValueError(f"Invalid scroll direction at index {i}")
            for key in ("amount", "pages"):
                if a.get(key) is not None and (type(a[key]) is not int or not 1 <= a[key] <= 100):
                    raise ValueError(f"Invalid scroll {key} at index {i}")
        if kind in ("type", "paste"):
            if not isinstance(a.get("text"), str) or len(a["text"]) > (200 if kind == "type" else 20000):
                raise ValueError(f"Invalid text at index {i}; use paste for long text")
            interval = a.get("interval", 0.02)
            if kind == "type" and (type(interval) not in (float, int)
                                   or not math.isfinite(interval) or not 0 <= interval <= 0.1):
                raise ValueError(f"Invalid typing interval at index {i}")
        if kind == "keys" and (not isinstance(a.get("keys"), str) or not 1 <= len(a["keys"]) <= 100):
            raise ValueError(f"Invalid keys at index {i}")
        if kind == "wait" and (type(a.get("ms")) is not int or not 0 <= a["ms"] <= 10000):
            raise ValueError(f"Invalid wait at index {i}; maximum 10000ms")


def do_batch_actions(actions: list[dict], timeout: float = 120) -> dict:
    """Validate all actions before dispatch; stop between native input calls."""
    try:
        _validate(actions)
        return _CONTROLLER.run(actions, _ACTION_HANDLERS, timeout)
    except ValueError as exc:
        return {"success": False, "executed": 0, "error": str(exc)}


def register(server) -> int:
    from mcp.server.fastmcp import Image as McpImage

    @server.tool()
    async def batch_actions(actions: list[dict], timeout: float = 120) -> list:
        """Execute up to 50 actions in order, and return one screenshot.

        Actions: click (x,y,button,clicks), type (text,interval), paste (text),
        keys (keys), scroll (x,y,direction,amount,pages), wait (ms).
        Use stop_batch to prevent later actions; an in-flight native call may finish.
        """
        result = await asyncio.to_thread(do_batch_actions, actions, timeout)
        if not result["success"]:
            return [f"Batch failed after {result['executed']} action(s): {result['error']}"]

        from openowl.tools.screenshot import capture_screenshot

        try:
            shot = await asyncio.to_thread(capture_screenshot)
        except Exception:
            return [f"Executed {result['executed']} action(s); final screenshot failed."]
        return [
            McpImage(data=base64.b64decode(shot["image"]), format="jpeg"),
            f"Executed {result['executed']} action(s): {result['summary']}. "
            f"Screenshot: {shot['width']}x{shot['height']}",
        ]

    @server.tool()
    def stop_batch() -> str:
        """Immediately request cancellation; no new batch steps after the current OS call."""
        if _CONTROLLER.stop():
            return "Cancellation requested. In-flight native input may still finish."
        return "No active batch."

    return 2
