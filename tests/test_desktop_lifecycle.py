"""Desktop availability and process lifecycle regressions."""

import os
import subprocess
import sys

import pytest


def test_desktop_mcp_registers_without_loading_gui_or_ocr():
    env = dict(os.environ)
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    result = subprocess.run(
        [sys.executable, "-c", """
import asyncio
import sys
from openowl.server import _build_server
names = {tool.name for tool in asyncio.run(_build_server({"desktop"}).list_tools())}
assert {"screenshot", "click_element", "find_text", "send_keys"} <= names
assert {"pyautogui", "rapidocr_onnxruntime", "onnxruntime", "cv2"}.isdisjoint(sys.modules)
"""],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(sys.platform == "darwin", reason="Darwin uses Apple Vision in-process.")
def test_ocr_timeout_releases_worker_slot(monkeypatch):
    from openowl.tools import ocr

    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        if len(calls) == 1:
            raise subprocess.TimeoutExpired(args, kwargs["timeout"])
        return subprocess.CompletedProcess(args, 0, b"[[], []]", b"")

    monkeypatch.setattr(ocr.subprocess, "run", run)
    with pytest.raises(RuntimeError, match="OCR worker exceeded"):
        ocr._run_ocr_parallel("image.png")
    assert ocr._run_ocr_parallel("image.png") == ([], [])
    args, options = calls[-1]
    assert args == [sys.executable, "-m", "openowl.tools.ocr_worker", "image.png"]
    if sys.platform == "win32":
        assert options["creationflags"] == subprocess.CREATE_NO_WINDOW



def test_only_authenticated_mcp_interaction_keeps_remote_process_alive():
    import asyncio

    from openowl.server import _BearerTokenMiddleware, _RequestActivity

    activity = _RequestActivity()
    activity.last_activity -= 999
    emitted = []

    async def send(message):
        emitted.append(message)

    async def app(scope, receive, send):
        if scope["method"] == "POST":
            assert activity.active == 1
        else:
            assert activity.active == 0

    async def requests():
        middleware = _BearerTokenMiddleware(app, "a" * 32, activity)
        scope = {"type": "http", "path": "/mcp", "method": "POST", "headers": []}
        await middleware(scope, None, send)
        assert emitted[0]["status"] == 401
        assert activity.expired(1)
        scope["headers"] = [(b"authorization", b"Bearer " + b"a" * 32)]
        await middleware({**scope, "method": "GET"}, None, send)
        assert activity.expired(1)
        await middleware(scope, None, send)
        assert activity.active == 0
        assert not activity.expired(1)

    asyncio.run(requests())



def test_watcher_stops_after_its_observation_window(monkeypatch):
    from openowl.tools import watcher

    monkeypatch.setattr(watcher, "do_list_windows", lambda: [])
    assert watcher.do_start_watcher(duration=0.05)["started"]
    worker = watcher._state.thread
    assert worker is not None
    worker.join(1)
    assert not worker.is_alive()
    assert not watcher.do_get_notifications()["watcher_running"]
