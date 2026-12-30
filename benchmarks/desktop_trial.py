"""Same-PC click benchmark for any computer-use agent; no external services.

Run: python benchmarks/desktop_trial.py
Use identical prompts and reset before each trial. Save JSON after each run.
"""

from __future__ import annotations

import json
import random
import statistics
import time
import tkinter as tk
from tkinter import filedialog

TARGETS = list("ABCDEFGHI")
ROUNDS = 12


class Trial:
    def __init__(self, root):
        self.root = root
        root.title("Open Eyes Desktop Benchmark")
        root.geometry("660x560")
        self.label = tk.Label(root, text="Desktop reaction trial", font=("Arial", 22))
        self.label.pack(pady=16)
        self.instructions = tk.Label(root, text="Click Start, then the requested letter each round.")
        self.instructions.pack()
        self.buttons = tk.Frame(root)
        self.buttons.pack(pady=18)
        for i, letter in enumerate(TARGETS):
            tk.Button(self.buttons, text=letter, width=9, height=3,
                      font=("Arial", 18), command=lambda v=letter: self.click(v)).grid(
                row=i // 3, column=i % 3, padx=5, pady=5
            )
        controls = tk.Frame(root)
        controls.pack()
        tk.Button(controls, text="Start / Reset", command=self.start).pack(side="left", padx=8)
        tk.Button(controls, text="Save JSON", command=self.save).pack(side="left", padx=8)
        self.running = False
        self.result = None

    def start(self):
        rng = random.Random(20261230)
        self.targets = [rng.choice(TARGETS)]
        for _ in range(ROUNDS - 1):
            self.targets.append(rng.choice([x for x in TARGETS if x != self.targets[-1]]))
        self.latencies = []
        self.misses = 0
        self.index = 0
        self.running = True
        self.result = None
        self.started = time.perf_counter()
        self.show_target()

    def show_target(self):
        self.label.config(text=f"Round {self.index + 1}/{ROUNDS}: click {self.targets[self.index]}")
        self.root.update_idletasks()
        self.shown = time.perf_counter()

    def click(self, letter):
        if not self.running:
            return
        now = time.perf_counter()
        if letter != self.targets[self.index]:
            self.misses += 1
            return
        self.latencies.append(round((now - self.shown) * 1000, 2))
        self.index += 1
        if self.index < ROUNDS:
            self.show_target()
            return
        self.running = False
        self.result = {
            "benchmark": "desktop-reaction-v1", "rounds": ROUNDS,
            "wrong_clicks": self.misses, "completed": self.index,
            "elapsed_seconds": round(now - self.started, 3),
            "median_reaction_ms": statistics.median(self.latencies),
            "max_reaction_ms": max(self.latencies),
            "reaction_ms": self.latencies,
        }
        self.label.config(text=f"Finished: {self.result['elapsed_seconds']}s | {self.misses} misses")
        print(json.dumps(self.result), flush=True)

    def save(self):
        if not self.result:
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")])
        if path:
            with open(path, "w", encoding="utf-8") as out:
                json.dump(self.result, out, indent=2)


if __name__ == "__main__":
    root = tk.Tk()
    Trial(root)
    root.mainloop()
