"""Visible agent cursor: a click-through ring/box drawn where Open Eyes acts.

The overlay runs in its own small process (tkinter, ~15 MB) so the MCP server
never holds GUI state. It starts on the first action, reads one command per
line on stdin, and exits when stdin closes (server gone) or after
``IDLE_EXIT_S`` idle seconds. Disable with ``OPEN_EYES_CURSOR=0``.

Commands (physical screen pixels):
    ring X Y [LABEL]      pulse a ring at X,Y (clicks, scrolls, hovers)
    box X Y W H [LABEL]   outline a rectangle (element highlight)
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading

IDLE_EXIT_S = 600
RING_MS = 700
BOX_MS = 1200
ACCENT = "#00e5ff"
KEY = "#010203"  # transparent colour key

_proc: subprocess.Popen | None = None
_lock = threading.Lock()


def enabled() -> bool:
    if os.environ.get("OPEN_EYES_CURSOR", "1").lower() in ("0", "false", "off", "no"):
        return False
    if sys.platform.startswith("linux"):
        # Tk overlays need X11 (XWayland counts); pure Wayland/headless: skip quietly.
        return bool(os.environ.get("DISPLAY"))
    return True


def _ensure() -> subprocess.Popen | None:
    global _proc
    if not enabled():
        return None
    with _lock:
        if _proc is not None and _proc.poll() is None:
            return _proc
        exe = sys.executable
        if sys.platform == "win32":
            pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
            exe = pyw if os.path.exists(pyw) else exe
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            _proc = subprocess.Popen(
                [exe, "-m", "openowl.tools.cursor_overlay"],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                text=True, bufsize=1, creationflags=flags,
            )
        except OSError:
            _proc = None
        return _proc


def _send(line: str) -> None:
    proc = _ensure()
    if proc is None or proc.stdin is None:
        return
    try:
        proc.stdin.write(line + "\n")
        proc.stdin.flush()
    except (OSError, ValueError):
        pass  # overlay died; never let the cursor break an action


def ring(x: int, y: int, label: str = "") -> None:
    _send(f"ring {int(x)} {int(y)} {label}".rstrip())


def box(x: int, y: int, w: int, h: int, label: str = "") -> None:
    _send(f"box {int(x)} {int(y)} {int(w)} {int(h)} {label}".rstrip())


def stop() -> None:
    global _proc
    with _lock:
        if _proc is not None:
            try:
                _proc.stdin.close()
            except (OSError, ValueError, AttributeError):
                pass
            _proc = None


# ---------------------------------------------------------------- overlay side

def _click_through(widget) -> None:
    if sys.platform != "win32":
        return
    import ctypes
    hwnd = ctypes.windll.user32.GetParent(widget.winfo_id())
    GWL_EXSTYLE, WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = (
        -20, 0x80000, 0x20, 0x80, 0x08000000)
    style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    ctypes.windll.user32.SetWindowLongW(
        hwnd, GWL_EXSTYLE,
        style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)


def _transparent_background(win) -> str:
    """Make *win* see-through where nothing is drawn; return the canvas colour.

    Windows: colour-key transparency. macOS: native transparent window.
    Linux/X11: Tk has no colour key, so use window alpha (needs a compositor
    for true translucency; without one the marker is simply opaque).
    """
    if sys.platform == "win32":
        win.attributes("-transparentcolor", KEY)
        return KEY
    if sys.platform == "darwin":
        try:
            win.attributes("-transparent", True)
            win.configure(bg="systemTransparent")
            return "systemTransparent"
        except Exception:
            pass
    try:
        win.attributes("-alpha", 0.75)
    except Exception:
        pass
    return "#000000"


def _run_overlay() -> None:  # pragma: no cover - needs a display
    import queue
    import tkinter as tk

    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (AttributeError, OSError):
            pass

    commands: queue.Queue[str] = queue.Queue()

    def reader():
        for line in sys.stdin:
            commands.put(line.strip())
        commands.put("__exit__")

    threading.Thread(target=reader, daemon=True).start()

    root = tk.Tk()
    root.withdraw()
    state = {"idle": 0}

    def popup(x, y, w, h, draw, ms):
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        bg = _transparent_background(win)
        win.geometry(f"{w}x{h}+{x}+{y}")
        canvas = tk.Canvas(win, width=w, height=h, bg=bg, highlightthickness=0)
        canvas.pack()
        draw(canvas)
        win.update_idletasks()
        _click_through(win)
        win.after(ms, win.destroy)

    def show_ring(x, y, label):
        size = 64

        def draw(c):
            c.create_oval(4, 4, size - 4, size - 4, outline=ACCENT, width=4)
            c.create_oval(size / 2 - 5, size / 2 - 5, size / 2 + 5, size / 2 + 5, fill=ACCENT, outline="")
        popup(x - size // 2, y - size // 2, size, size, draw, RING_MS)
        if label:
            show_label(x + size // 2, y - size // 2, label, RING_MS)

    def show_box(x, y, w, h, label):
        pad = 4

        def draw(c):
            c.create_rectangle(2, 2, w + 2 * pad - 2, h + 2 * pad - 2, outline=ACCENT, width=3)
        popup(x - pad, y - pad, w + 2 * pad, h + 2 * pad, draw, BOX_MS)
        if label:
            show_label(x, y - 28, label, BOX_MS)

    def show_label(x, y, text, ms):
        width = 12 + 8 * len(text)

        def draw(c):
            c.create_rectangle(0, 0, width, 24, fill="#102030", outline=ACCENT)
            c.create_text(6, 12, anchor="w", text=text, fill="white", font=("Segoe UI", 10, "bold"))
        popup(x, max(0, y), width, 24, draw, ms)

    def pump():
        try:
            while True:
                cmd = commands.get_nowait()
                state["idle"] = 0
                if cmd == "__exit__":
                    root.destroy()
                    return
                parts = cmd.split(" ")
                try:
                    if parts[0] == "ring":
                        show_ring(int(parts[1]), int(parts[2]), " ".join(parts[3:]))
                    elif parts[0] == "box":
                        show_box(int(parts[1]), int(parts[2]), int(parts[3]), int(parts[4]),
                                 " ".join(parts[5:]))
                except (IndexError, ValueError):
                    pass
        except queue.Empty:
            pass
        state["idle"] += 50
        if state["idle"] >= IDLE_EXIT_S * 1000:
            root.destroy()
            return
        root.after(50, pump)

    root.after(50, pump)
    root.mainloop()


if __name__ == "__main__":  # pragma: no cover
    _run_overlay()
