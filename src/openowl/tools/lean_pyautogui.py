"""Import pyautogui without dragging in OpenCV/numpy/OpenBLAS.

pyautogui imports pyscreeze, which imports ``cv2`` when it is installed (only
for image-matching ``locateOnScreen``, which Open Eyes never calls). On Windows
that one import costs ~370 MB of private memory per server process. Hiding
cv2 during the import makes pyscreeze take its built-in no-OpenCV path, and
the entry is removed afterwards so code that really needs cv2 can still load it.
"""

from __future__ import annotations

import sys
from functools import lru_cache


@lru_cache(maxsize=1)
def load_pyautogui():
    already_loaded = "cv2" in sys.modules
    if not already_loaded:
        sys.modules["cv2"] = None  # type: ignore[assignment]  # ImportError on import
    try:
        import pyautogui
    finally:
        if not already_loaded and sys.modules.get("cv2", 0) is None:
            del sys.modules["cv2"]
    return pyautogui
