"""Compare independently scored GUI trials; never invent a missing score."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

TASK_NAMES = ("Visual target", "Text entry", "Dropdown", "Checkboxes", "Radio choice",
              "Numeric input", "List selection", "Ordering", "Dynamic sequence", "Multi-field form")


def validate(result: dict) -> dict[int, dict]:
    tasks = {}
    for item in result["tasks"]:
        number = item["task"]
        if type(number) is not int or not 1 <= number <= 10 or number in tasks:
            raise ValueError("Unexpected duplicate/invalid task number")
        if item["name"] != TASK_NAMES[number - 1]:
            raise ValueError("Task names do not match the fixed suite")
        elapsed, failures = item["elapsed_s"], item["failed_checks"]
        if (type(item["success"]) is not bool or type(elapsed) not in (int, float)
                or not math.isfinite(elapsed) or elapsed < 0 or type(failures) is not int or failures < 0):
            raise ValueError("Invalid objective task result")
        tasks[number] = item
    if result["completed"] != sum(item["success"] for item in tasks.values()):
        raise ValueError("Completion total disagrees with individual results")
    return tasks


def compare(a: dict, b: dict) -> dict:
    if a.get("single_task") or b.get("single_task"):
        raise ValueError("Single-task diagnostics are not full-suite trials")
    if a.get("task_timeout_s") != b.get("task_timeout_s"):
        raise ValueError("Per-task deadlines differ; run matched trials")
    left, right = validate(a), validate(b)
    rows = []
    for i, name in enumerate(TASK_NAMES, 1):
        a_result, b_result = left.get(i), right.get(i)
        rows.append({"task": i, "name": name, "a": a_result, "b": b_result,
                     "a_minus_b_seconds": round(a_result["elapsed_s"] - b_result["elapsed_s"], 3)
                     if a_result and b_result and a_result["success"] and b_result["success"] else None})
    return {"runner_a": a["runner"], "runner_b": b["runner"],
            "verified_a": a["completed"], "verified_b": b["completed"],
            "recorded_a": len(left), "recorded_b": len(right),
            "recorded_seconds_a": round(sum(x["elapsed_s"] for x in left.values()), 3),
            "recorded_seconds_b": round(sum(x["elapsed_s"] for x in right.values()), 3),
            "tasks": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial_a", type=Path)
    parser.add_argument("trial_b", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = compare(json.loads(args.trial_a.read_text(encoding="utf-8")),
                     json.loads(args.trial_b.read_text(encoding="utf-8")))
    value = json.dumps(result, indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as file:
            file.write(value + "\n")
    else:
        print(value)


if __name__ == "__main__":
    main()
