"""pyautogui must load without OpenCV (pyscreeze pulls cv2 + numpy + OpenBLAS: ~370 MB)."""

import sys

from openowl.tools import lean_pyautogui

FAKE_PYAUTOGUI = """
try:
    import cv2  # noqa: F401
    CV2_SEEN = True
except ImportError:
    CV2_SEEN = False
"""


def _install_fake(tmp_path, monkeypatch):
    (tmp_path / "pyautogui.py").write_text(FAKE_PYAUTOGUI)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "pyautogui", raising=False)
    lean_pyautogui.load_pyautogui.cache_clear()


def test_cv2_hidden_during_import_and_restored(tmp_path, monkeypatch):
    _install_fake(tmp_path, monkeypatch)
    monkeypatch.delitem(sys.modules, "cv2", raising=False)
    module = lean_pyautogui.load_pyautogui()
    assert module.CV2_SEEN is False
    assert "cv2" not in sys.modules  # later code can still import the real cv2
    lean_pyautogui.load_pyautogui.cache_clear()


def test_already_loaded_cv2_left_alone(tmp_path, monkeypatch):
    _install_fake(tmp_path, monkeypatch)
    sentinel = object()
    monkeypatch.setitem(sys.modules, "cv2", sentinel)
    lean_pyautogui.load_pyautogui()
    assert sys.modules["cv2"] is sentinel
    lean_pyautogui.load_pyautogui.cache_clear()


def test_openblas_pool_limited_by_default():
    import os

    import openowl  # noqa: F401

    assert os.environ.get("OPENBLAS_NUM_THREADS")
