"""AT-SPI accessibility for an existing Linux GUI session."""

from collections import deque
from itertools import islice

_MAX_NODES = 1_000
_WINDOW_ROLES = {"dialog", "frame", "window", "alert"}
_ROLE_ALIASES = {
    "button": {"button", "pushbutton", "togglebutton"},
    "edit": {"entry", "passwordtext", "text"},
    "tabitem": {"pagetab"},
    "document": {"documentframe", "documentweb", "documenttext"},
    "hyperlink": {"link"},
}


def _api():
    try:
        import pyatspi
    except ImportError as exc:
        raise RuntimeError(
            "Linux accessibility needs python3-pyatspi and at-spi2-core. "
            "Use the distribution's Python with its system packages available."
        ) from exc
    return pyatspi


def _walk(root, max_depth: int):
    queue = deque([(root, 0)])
    remaining = _MAX_NODES - 1
    while queue:
        node, depth = queue.popleft()
        yield node, depth
        if depth >= max_depth or not remaining:
            continue
        try:
            for child in islice(node, remaining):
                if child is not None:
                    queue.append((child, depth + 1))
                    remaining -= 1
        except Exception:
            continue  # The app may close while enumerating its children.


def _window(api, title: str | None):
    desktop = api.Registry.getDesktop(0)
    if desktop is None:
        raise RuntimeError("No AT-SPI registry is available in the desktop session.")
    windows = []
    for node, depth in _walk(desktop, 2):
        if depth != 2:
            continue
        try:
            if node.getRoleName() in _WINDOW_ROLES:
                state = node.getState()
                if state.contains(api.STATE_SHOWING):
                    windows.append((node, node.name or "", state.contains(api.STATE_ACTIVE)))
        except Exception:
            continue
    if not title:
        for node, _, active in windows:
            if active:
                return node
        raise RuntimeError("No active accessible window. Pass its window_title explicitly.")

    title = title.casefold()
    exact = [node for node, label, _ in windows if title == label.casefold()]
    matches = exact or [node for node, label, _ in windows if title in label.casefold()]
    if len(matches) != 1:
        reason = "matches more than one window" if matches else "matched no accessible window"
        raise RuntimeError(f"Window title {title!r} {reason}.")
    return matches[0]


def _role_key(role: str) -> str:
    return "".join(role.casefold().split())


def _matches_role(actual: str, requested: str | None) -> bool:
    if not requested:
        return True
    key = _role_key(requested)
    return _role_key(actual) in _ROLE_ALIASES.get(key, {key})


def _element(api, node, name: str, role: str, depth: int) -> dict:
    info = {"name": name, "role": role, "x": 0, "y": 0, "width": 0, "height": 0,
            "value": "", "depth": depth}
    try:
        state = node.getState()
        if state.contains(api.STATE_VISIBLE) and state.contains(api.STATE_SHOWING):
            rect = node.queryComponent().getExtents(api.DESKTOP_COORDS)
            if rect.width > 0 and rect.height > 0:
                info.update(x=rect.x, y=rect.y, width=rect.width, height=rect.height)
    except Exception:
        pass  # Some accessible nodes expose actions without screen geometry.
    return info


def _select(api, window, name, role, max_depth: int, focused: bool = False):
    search = name.casefold() if name else ""
    matches = []
    for node, depth in _walk(window, max_depth):
        if not depth:
            continue
        try:
            label = node.name or ""
            kind = node.getRoleName()
            if search not in label.casefold() or not _matches_role(kind, role):
                continue
            if focused and not node.getState().contains(api.STATE_FOCUSED):
                continue
            matches.append((node, label, kind, depth))
            if focused or len(matches) == 200:
                break
        except Exception:
            continue
    if search:
        matches.sort(key=lambda element: element[1].casefold() != search)
    return matches


def list_elements(window_title=None, max_depth=5, role=None, name=None, focused=False):
    try:
        api = _api()
        window = _window(api, window_title)
        matches = _select(api, window, name, role, max_depth, focused)
        elements = [_element(api, *match) for match in matches]
        return {"elements": elements, "count": len(elements)}
    except Exception as exc:
        return {"elements": [], "error": str(exc)}


def activate_element(name, role, window_title, index):
    try:
        api = _api()
        window = _window(api, window_title)
        matches = _select(api, window, name, role, 24)
        if not 0 <= index < len(matches):
            return {"success": False, "error": "No accessible element matches that selector and index."}
        node, label, kind, depth = matches[index]
        state = node.getState()
        if not state.contains(api.STATE_SENSITIVE):
            return {"success": False, "error": f"{label or kind!r} is disabled."}
        if not state.contains(api.STATE_SHOWING):
            return {"success": False, "error": f"{label or kind!r} is outside the visible area."}
        element = _element(api, node, label, kind, depth)
        try:
            action = node.queryAction()
        except NotImplementedError:
            action = None
        if action is not None:
            for i in range(action.nActions):
                candidate = action.getName(i)
                if candidate.casefold() in {"activate", "click", "open", "press", "jump"}:
                    if not action.doAction(i):
                        return {"success": False, "error": f"The application rejected {candidate!r}."}
                    return {"success": True, "element": element, "method": "at-spi",
                            "native_action": candidate}
        if _matches_role(kind, "Edit") and node.queryComponent().grabFocus():
            return {"success": True, "element": element, "method": "at-spi", "native_action": "focus"}
        return {"success": False, "error": f"{label or kind!r} exposes no activation action."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}
