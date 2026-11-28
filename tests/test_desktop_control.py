"""Scan-coded keyboard, visible agent cursor, and layout-safe click scaling."""

from unittest.mock import MagicMock, patch

from openowl.tools import cursor_overlay, win_keyboard


class FakeUser32:
    """VkKeyScanW/MapVirtualKeyW for a US layout subset."""

    VK = {"a": 0x41, "A": 0x141, "!": 0x131, " ": 0x20, "1": 0x31}

    def VkKeyScanW(self, code):
        return self.VK.get(chr(code), -1)

    def MapVirtualKeyW(self, vk, _mode):
        return {0x41: 0x1E, 0x10: 0x2A, 0x31: 0x02, 0x20: 0x39, 0x0D: 0x1C, 0x26: 0x48}.get(vk, 0)


def _events(char):
    with patch.object(win_keyboard, "_user32", return_value=FakeUser32()):
        return win_keyboard._char_events(char)


def test_plain_key_carries_scan_code():
    down, up = _events("a")
    assert (down.u.ki.wVk, down.u.ki.wScan) == (0x41, 0x1E)
    assert up.u.ki.dwFlags & win_keyboard.KEYEVENTF_KEYUP


def test_shifted_char_wraps_shift_with_scan_codes():
    events = _events("!")
    assert [e.u.ki.wVk for e in events] == [0x10, 0x31, 0x31, 0x10]
    assert events[0].u.ki.wScan == 0x2A


def test_char_without_layout_key_falls_back_to_unicode():
    down, up = _events("é")
    assert down.u.ki.dwFlags & win_keyboard.KEYEVENTF_UNICODE
    assert down.u.ki.wScan == ord("é")


def test_extended_keys_flagged():
    with patch.object(win_keyboard, "_user32", return_value=FakeUser32()):
        up_arrow = win_keyboard._key_input(0x26, False)
    assert up_arrow.u.ki.dwFlags & win_keyboard.KEYEVENTF_EXTENDEDKEY


def test_type_text_paces_every_transition():
    sent = []
    with patch.object(win_keyboard, "_user32", return_value=FakeUser32()), \
         patch.object(win_keyboard, "_send", side_effect=lambda evs: sent.append(len(evs))), \
         patch.object(win_keyboard.time, "sleep"):
        win_keyboard.type_text("A1")
    assert sent == [1] * 6  # shift, a, a, shift + 1, 1: one event per SendInput


def test_cursor_overlay_disabled_by_env(monkeypatch):
    monkeypatch.setenv("OPEN_EYES_CURSOR", "0")
    assert cursor_overlay.enabled() is False
    assert cursor_overlay._ensure() is None


def test_cursor_overlay_skips_headless_linux(monkeypatch):
    monkeypatch.setenv("OPEN_EYES_CURSOR", "1")
    monkeypatch.setattr(cursor_overlay.sys, "platform", "linux")
    monkeypatch.delenv("DISPLAY", raising=False)
    assert cursor_overlay.enabled() is False
    monkeypatch.setenv("DISPLAY", ":0")
    assert cursor_overlay.enabled() is True


def test_cursor_overlay_writes_commands(monkeypatch):
    monkeypatch.setattr(cursor_overlay, "enabled", lambda: True)
    proc = MagicMock()
    proc.poll.return_value = None
    monkeypatch.setattr(cursor_overlay, "_proc", proc)
    cursor_overlay.ring(10, 20, "click")
    cursor_overlay.box(1, 2, 3, 4, "Send")
    written = [c.args[0] for c in proc.stdin.write.call_args_list]
    assert written == ["ring 10 20 click\n", "box 1 2 3 4 Send\n"]


def test_region_capture_does_not_reset_click_scale():
    from PIL import Image

    from openowl.tools import screenshot

    screenshot._last_screenshot_scale = 1.5
    with patch.object(screenshot, "_grab_monitor", return_value=Image.new("RGB", (1920, 1080))), \
         patch.object(screenshot, "screenshot_manager", MagicMock()):
        screenshot.capture_screenshot(region={"x": 0, "y": 0, "w": 300, "h": 40})
    assert screenshot._last_screenshot_scale == 1.5
