"""Windows keyboard injection that remote-desktop clients, VMs and games accept.

pyautogui uses ``keybd_event(vk, 0, ...)``: scan code 0. Chrome Remote Desktop,
browser RDP/VNC clients, Hyper-V/VMware consoles and DirectInput games key off
the *physical* scan code (``KeyboardEvent.code``), so those keystrokes vanish
while real typing works. This module sends ``SendInput`` events carrying both
the virtual key and its scan code (plus the extended flag), and falls back to
``KEYEVENTF_UNICODE`` only for characters that have no key on the layout.
"""

from __future__ import annotations

import ctypes
import time
from collections.abc import Iterable, Sequence
from ctypes import wintypes

INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
MAPVK_VK_TO_VSC_EX = 4

VK_SHIFT, VK_CONTROL, VK_MENU = 0x10, 0x11, 0x12

# Keys whose scan code needs the E0 prefix (KEYEVENTF_EXTENDEDKEY).
_EXTENDED_VKS = {
    0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28,  # PgUp PgDn End Home arrows
    0x2D, 0x2E,  # Insert Delete
    0x5B, 0x5C, 0x5D,  # Win keys, Apps
    0xA3, 0xA5,  # RCtrl RAlt
    0x6F, 0x90, 0x2C,  # Numpad /, NumLock, PrintScreen
}

KEY_NAMES = {
    "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B,
    "backspace": 0x08, "delete": 0x2E, "del": 0x2E, "insert": 0x2D, "space": 0x20,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "pgup": 0x21, "pgdn": 0x22,
    "shift": VK_SHIFT, "ctrl": VK_CONTROL, "control": VK_CONTROL, "alt": VK_MENU,
    "win": 0x5B, "winleft": 0x5B, "cmd": 0x5B, "super": 0x5B, "apps": 0x5D, "menu": 0x5D,
    "capslock": 0x14, "printscreen": 0x2C, "prtsc": 0x2C,
    **{f"f{i}": 0x6F + i for i in range(1, 25)},
}


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT), ("_pad", ctypes.c_byte * 32)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


def _user32():
    return ctypes.WinDLL("user32", use_last_error=True)


def _key_input(vk: int, up: bool) -> _INPUT:
    scan = _user32().MapVirtualKeyW(vk, MAPVK_VK_TO_VSC_EX) & 0xFF
    flags = KEYEVENTF_KEYUP if up else 0
    if vk in _EXTENDED_VKS:
        flags |= KEYEVENTF_EXTENDEDKEY
    inp = _INPUT(type=INPUT_KEYBOARD)
    inp.u.ki = _KEYBDINPUT(vk, scan, flags, 0, 0)
    return inp


def _unicode_input(char: str, up: bool) -> _INPUT:
    inp = _INPUT(type=INPUT_KEYBOARD)
    flags = KEYEVENTF_UNICODE | (KEYEVENTF_KEYUP if up else 0)
    inp.u.ki = _KEYBDINPUT(0, ord(char), flags, 0, 0)
    return inp


def _send(events: Sequence[_INPUT]) -> None:
    if not events:
        return
    arr = (_INPUT * len(events))(*events)
    sent = _user32().SendInput(len(events), arr, ctypes.sizeof(_INPUT))
    if sent != len(events):
        raise OSError(ctypes.get_last_error(), "SendInput was blocked (UIPI or secure desktop)")


def key_name_to_vk(name: str) -> int:
    key = name.strip().lower()
    if key in KEY_NAMES:
        return KEY_NAMES[key]
    if len(name) == 1:
        res = _user32().VkKeyScanW(ord(name))
        if res != -1 and (res & 0xFF) != 0xFF:
            return res & 0xFF
    raise ValueError(f"Unknown key: {name!r}")


def _char_events(char: str) -> list[_INPUT]:
    if char == "\n":
        return [_key_input(0x0D, False), _key_input(0x0D, True)]
    if char == "\r":
        return []
    res = _user32().VkKeyScanW(ord(char))
    if res == -1 or (res & 0xFF) == 0xFF:
        return [_unicode_input(char, False), _unicode_input(char, True)]
    vk, shift_state = res & 0xFF, (res >> 8) & 0xFF
    mods = [m for bit, m in ((1, VK_SHIFT), (2, VK_CONTROL), (4, VK_MENU)) if shift_state & bit]
    down = [_key_input(m, False) for m in mods]
    up = [_key_input(m, True) for m in reversed(mods)]
    return down + [_key_input(vk, False), _key_input(vk, True)] + up


# Remote-desktop clients sample the keyboard state; events packed into one
# SendInput call get merged or lose their Shift. Pace every key transition.
EVENT_GAP_S = 0.012


def _send_paced(events: Sequence[_INPUT], gap: float = EVENT_GAP_S) -> None:
    for event in events:
        _send([event])
        time.sleep(gap)


def type_text(text: str, interval: float = 0.0) -> None:
    """Type *text* with scan-coded, paced key events (one character at a time)."""
    for char in text:
        _send_paced(_char_events(char))
        if interval:
            time.sleep(interval)


def press(name: str) -> None:
    vk = key_name_to_vk(name)
    _send([_key_input(vk, False), _key_input(vk, True)])


def hotkey(names: Iterable[str]) -> None:
    vks = [key_name_to_vk(n) for n in names]
    _send_paced([_key_input(v, False) for v in vks] + [_key_input(v, True) for v in reversed(vks)])


def key_down(name: str) -> None:
    _send([_key_input(key_name_to_vk(name), False)])


def key_up(name: str) -> None:
    _send([_key_input(key_name_to_vk(name), True)])


def release_modifiers() -> None:
    """Release every modifier so a lost key-up can never leave Ctrl/Alt stuck."""
    _send([_key_input(v, True) for v in (VK_SHIFT, VK_CONTROL, VK_MENU, 0x5B)])
