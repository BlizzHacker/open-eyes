"""Capture failures (e.g. mss BitBlt on a locked or busy desktop) must not block input."""

from unittest.mock import MagicMock, patch

import mss
from PIL import Image


class TestGrabFallback:
    def test_falls_back_to_imagegrab_when_mss_bitblt_fails(self):
        from openowl.tools import screenshot

        geometry = {"left": 0, "top": 0, "width": 200, "height": 100}
        fake_mss = MagicMock()
        fake_mss.__enter__.return_value.monitors = [geometry, geometry]
        fake_mss.__enter__.return_value.grab.side_effect = mss.exception.ScreenShotError("BitBlt")
        grabbed = Image.new("RGB", (200, 100))

        with patch("openowl.tools.screenshot.mss.mss", return_value=fake_mss), \
             patch("PIL.ImageGrab.grab", return_value=grabbed) as grab:
            img = screenshot._grab_monitor(1)

        assert img.size == (200, 100)
        grab.assert_called_once_with(bbox=(0, 0, 200, 100), all_screens=True)
        assert fake_mss.__enter__.return_value.grab.call_count == screenshot.MSS_ATTEMPTS


class TestClickSurvivesCaptureFailure:
    def test_click_still_happens_when_verification_capture_fails(self):
        backend = MagicMock()
        with patch("openowl.tools.input_tools.get_pointer_backend", return_value=backend), \
             patch("openowl.tools.target_window.ensure_focus"), \
             patch("openowl.tools.screenshot.capture_screenshot", side_effect=RuntimeError("BitBlt")), \
             patch("openowl.tools.windows.get_foreground_title", return_value="MyApp"):
            from openowl.tools.input_tools import do_click
            result = do_click(640, 400)

        backend.click.assert_called_once()
        assert result["action"] == "click"
        assert result["visual_change"] is False

    def test_scroll_still_happens_when_verification_capture_fails(self):
        backend = MagicMock()
        with patch("openowl.tools.input_tools.get_pointer_backend", return_value=backend), \
             patch("openowl.tools.target_window.ensure_focus"), \
             patch("openowl.tools.screenshot.capture_screenshot", side_effect=RuntimeError("BitBlt")):
            from openowl.tools.input_tools import do_scroll
            result = do_scroll(640, 400, "down", amount=3)

        backend.scroll.assert_called_once_with(-3)
        assert "scroll_warning" not in result
