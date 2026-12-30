"""Deterministic headless regression tests for the realtime primitives."""

import threading
import time
import unittest

from openowl.tools.action_sequence import ActionSequence
from openowl.tools.live import LiveFrames


class TestLive(unittest.TestCase):
    def test_frames_advance_and_stop(self):
        broker = LiveFrames(lambda: {"image": "fixture"})
        lease = broker.start(fps=15)
        try:
            first = broker.next(lease)
            self.assertIsNotNone(first)
            second = broker.next(lease, first.sequence)
            self.assertGreater(second.sequence, first.sequence)
            with self.assertRaises(PermissionError):
                broker.next("invalid")
            with self.assertRaises(RuntimeError):
                broker.start()
        finally:
            broker.stop(lease)
        self.assertIsNone(broker.next(lease))

    def test_latest_only_and_expiration(self):
        broker = LiveFrames(lambda: {"image": "fixture"})
        lease = broker.start(fps=15, duration_seconds=1)
        first = broker.next(lease)
        deadline = time.monotonic() + 0.8
        second = first
        while second.sequence < first.sequence + 3 and time.monotonic() < deadline:
            second = broker.next(lease, second.sequence)
        self.assertGreaterEqual(second.sequence, first.sequence + 3)
        self.assertIsNone(broker.next(lease, 100000, 1500))

    def test_capture_failure_is_reported(self):
        def fail():
            raise OSError("sensitive backend detail")

        broker = LiveFrames(fail)
        lease = broker.start()
        with self.assertRaisesRegex(RuntimeError, "Screen capture failed: OSError"):
            broker.next(lease)

    def test_stop_during_capture_discards_frame(self):
        entered = threading.Event()
        release = threading.Event()

        def capture():
            entered.set()
            release.wait(2)
            return {"image": "fixture"}

        broker = LiveFrames(capture)
        lease = broker.start()
        self.assertTrue(entered.wait(1))
        broker.stop(lease)
        release.set()
        self.assertIsNone(broker.next(lease))


class TestActionSequence(unittest.TestCase):
    def test_cancel_between_actions(self):
        sequence = ActionSequence()
        entered = threading.Event()
        unblock = threading.Event()
        calls = []
        result = []

        def click(action):
            calls.append(action["id"])
            entered.set()
            unblock.wait(2)

        worker = threading.Thread(target=lambda: result.append(sequence.run(
            [{"action": "click", "id": 1}, {"action": "click", "id": 2}], {"click": click}
        )))
        worker.start()
        try:
            self.assertTrue(entered.wait(1))
            self.assertFalse(sequence.run([{"action": "click", "id": 3}], {"click": click})["success"])
            self.assertTrue(sequence.stop())
        finally:
            unblock.set()
            worker.join(3)
        self.assertEqual(calls, [1])
        self.assertFalse(result[0]["success"])
        self.assertEqual(result[0]["executed"], 1)

    def test_wait_deadline(self):
        sequence = ActionSequence()
        calls = []
        result = sequence.run(
            [{"action": "wait", "ms": 500}, {"action": "click"}],
            {"click": calls.append}, timeout=0.02,
        )
        self.assertFalse(result["success"])
        self.assertEqual(calls, [])

    def test_success_order(self):
        sequence = ActionSequence()
        calls = []
        result = sequence.run(
            [{"action": "click", "id": 1}, {"action": "click", "id": 2}],
            {"click": lambda a: calls.append(a["id"])},
        )
        self.assertTrue(result["success"])
        self.assertEqual(calls, [1, 2])


if __name__ == "__main__":
    unittest.main()
