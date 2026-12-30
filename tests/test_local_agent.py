"""Tests for local model action validation and autonomous loop."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openowl.local_agent import (
    Interruption,
    Observation,
    changed,
    ocr_targets,
    parse_action,
    popup_allowed,
    popup_within,
    run,
)


class TestLocalAgent(unittest.TestCase):
    def test_valid_actions(self):
        self.assertEqual(parse_action('{"action":"click","x":500,"y":0}')["x"], 500)
        self.assertEqual(parse_action('{"action":"type","text":"Move Weight"}')["text"], "Move Weight")
        self.assertEqual(parse_action('{"action":"key","key":"ctrl+a"}')["key"], "ctrl+a")
        self.assertEqual(parse_action('{"action":"click_id","id":3}')["id"], 3)
        self.assertEqual(parse_action('{"action":"fill_id","id":3,"text":"7"}')["text"], "7")
        self.assertEqual(parse_action('{"action":"fill","x":500,"y":400,"text":"Riley"}')["x"], 500)
        self.assertEqual(parse_action('{"action":"keys","keys":["home","down","enter"]}')["keys"][-1], "enter")
        self.assertEqual(parse_action('```json\n{"action":"done"}\n```')["action"], "done")

    def test_reject_untrusted_actions(self):
        for raw in (
            '{"action":"shell","command":"echo test"}',
            '{"action":"click","x":-1,"y":0}',
            '{"action":"click","x":true,"y":0}',
            '{"action":"click","x":1,"y":0,"extra":true}',
            '{"action":"key","key":"alt+f4"}',
            '{"action":"keys","keys":["alt+f4"]}',
            '{"action":"click_id","id":true}',
            '{"action":"fill_id","id":3,"text":"line\\nnew"}',
            '{"action":"fill","x":9999,"y":400,"text":"Riley"}',
            '{"action":"type","text":"line\\nnew"}',
            '{"action":"done"} trailing',
            '[]',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_action(raw)

    def test_observe_decide_act_loop(self):
        class FakeModel:
            def __init__(self):
                self.replies = iter(['{"action":"click","x":500,"y":500}', '{"action":"done"}'])

            def next(self, image, task, history):
                return next(self.replies)

        class FakeWindow:
            def __init__(self):
                self.acted = []

            def observe(self):
                return Observation("frame", (0, 0, 800, 600), (0, 0), fingerprint=b"\x00" * 100)

            def act(self, action, observation):
                self.acted.append(action)
                return True

        window = FakeWindow()
        with patch("openowl.local_agent.time.sleep"):
            result = run(FakeModel(), window, "click target")
        self.assertEqual(result["steps"], 1)
        self.assertEqual(len(window.acted), 1)

    def test_ocr_target_mapping(self):
        rows = [[[[10, 20], [30, 20], [30, 40], [10, 40]], "Neptune", 0.95],
                [[[0, 0], [1, 0], [1, 1], [0, 1]], "noise", 0.1]]
        targets = ocr_targets(rows, 101, 101)
        self.assertEqual(targets, ({"id": 1, "text": "Neptune", "x": 200, "y": 300},))

    def test_stale_frame_detection(self):
        self.assertFalse(changed(bytes(100), bytes(100)))
        self.assertTrue(changed(bytes(100), bytes([255]) * 100))

    def test_popup_isolation(self):
        self.assertTrue(popup_allowed("TkTopLevel", 0x80000000))
        self.assertTrue(popup_allowed("ComboLBox", 0x80000000))
        self.assertFalse(popup_allowed("TkTopLevel", 0x80c00000))
        self.assertFalse(popup_allowed("OtherApp", 0x80000000))
        self.assertFalse(popup_allowed("TkTopLevel", 0))
        self.assertTrue(popup_allowed("TkTopLevel", 0x56000008))
        self.assertFalse(popup_allowed("OtherApp", 0x56000008))
        self.assertTrue(popup_within((150, 150, 450, 200), (100, 100, 900, 700)))
        self.assertFalse(popup_within((0, 0, 450, 200), (100, 100, 900, 700)))
        self.assertFalse(popup_within((100, 100, 900, 700), (100, 100, 900, 700)))

    def test_cursor_interruption_replans_without_replaying_stale_action(self):
        class FakeModel:
            def __init__(self):
                self.replies = iter(['{"action":"click","x":100,"y":100}',
                                     '{"action":"click","x":200,"y":200}', '{"action":"done"}'])
            def next(self, observation, task, history):
                return next(self.replies)

        class FakeWindow:
            def __init__(self):
                self.observations = 0
                self.clicked = []
                self.pauses = 0
            def observe(self):
                self.observations += 1
                return Observation("frame", (0,0,800,600), (0,0), fingerprint=bytes(100))
            def act(self, action, observation):
                if action["x"] == 100:
                    raise Interruption("cursor moved")
                self.clicked.append(action["x"])
                return True
            def wait_ready(self, deadline, stop_file):
                self.pauses += 1
                return True

        window = FakeWindow()
        with patch("openowl.local_agent.time.sleep"):
            result = run(FakeModel(), window, "test")
        self.assertEqual(window.clicked, [200])
        self.assertEqual(window.observations, 3)
        self.assertEqual(window.pauses, 1)
        self.assertEqual(result["interruptions"], 1)

    def test_foreground_does_not_automatically_refocus(self):
        class FakeWindow:
            def observe(self):
                raise Interruption("lost foreground")
            def wait_ready(self, deadline, stop_file):
                return False
        result = run(None, FakeWindow(), "test")
        self.assertEqual(result["steps"], 0)
        self.assertEqual(result["stopped"], "interruption timeout or stop")

    def test_strict_mode_stops_on_interruption(self):
        class FakeWindow:
            def observe(self):
                raise Interruption("lost foreground")
        with self.assertRaises(Interruption):
            run(None, FakeWindow(), "test", resume_seconds=0)

    def test_escape_remains_fatal(self):
        class FakeWindow:
            def observe(self):
                raise RuntimeError("Emergency stop: Escape")
        with self.assertRaisesRegex(RuntimeError, "Emergency stop"):
            run(None, FakeWindow(), "test")
    def test_stop_file_prevents_dispatch(self):
        with tempfile.TemporaryDirectory() as directory:
            stop = Path(directory) / "stop"
            stop.touch()
            result = run(None, None, "test", stop_file=stop)
            self.assertEqual(result["steps"], 0)
            self.assertEqual(result["stopped"], "local stop requested")


if __name__ == "__main__":
    unittest.main()
