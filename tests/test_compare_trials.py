"""Score paired trials without silently treating unattempted tasks as passes."""

import unittest

from benchmarks.compare_trials import compare


def fixture(runner, success=True):
    return {"runner": runner, "completed": int(success), "task_timeout_s": 60,
            "tasks": [{"task": 1, "name": "Visual target", "success": success,
                       "elapsed_s": 3 if success else 60, "failed_checks": 0}]}


class TestCompareTrials(unittest.TestCase):
    def test_missing_tasks_remain_missing(self):
        result = compare(fixture("Qwen4"), fixture("Skydive", False))
        self.assertEqual(result["verified_a"], 1)
        self.assertEqual(result["verified_b"], 0)
        self.assertIsNone(result["tasks"][0]["a_minus_b_seconds"])
        self.assertIsNone(result["tasks"][1]["a"])

    def test_mismatched_task_timeout_is_rejected(self):
        a, b = fixture("A"), fixture("B")
        b["task_timeout_s"] = 30
        with self.assertRaises(ValueError):
            compare(a, b)

    def test_inconsistent_total_is_rejected(self):
        a, b = fixture("A"), fixture("B")
        b["completed"] = 0
        with self.assertRaises(ValueError):
            compare(a, b)
