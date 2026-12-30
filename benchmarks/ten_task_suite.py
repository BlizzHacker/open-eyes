"""Ten GUI-only tasks with independent scoring, identical on both systems."""

from __future__ import annotations

import argparse
import json
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

TITLE = "Open Eyes vs Skydive - Ten Task Suite"

TASKS = [
    ("Visual target", "Click the green button labeled ORBIT."),
    ("Text entry", "Enter exactly: Move Weight 2026"),
    ("Dropdown", "Select Neptune from the destination dropdown."),
    ("Checkboxes", "Enable Audio and Network only; leave Video disabled."),
    ("Radio choice", "Select High quality."),
    ("Numeric input", "Set the quantity to 7."),
    ("List selection", "Select the item Sapphire in the list."),
    ("Ordering", "Move Gamma above Alpha and Beta."),
    ("Dynamic sequence", "Click each requested letter until the sequence is complete."),
    ("Multi-field form", "Set name to Riley, region to West, priority to High, and enable Notify."),
]


class Suite:
    def __init__(self, root: tk.Tk, runner: str, output: Path, task_timeout: int,
                 single_task: int | None = None, completion_stop_file: Path | None = None):
        self.root, self.runner, self.output = root, runner, output
        self.task_timeout = task_timeout
        self.completion_stop_file = completion_stop_file
        self.single_task = single_task
        self.timer = None
        self.successes = 0
        self.index = single_task - 1 if single_task else 0
        self.end = single_task if single_task else len(TASKS)
        self.results = []
        self.attempts = 0
        self.started = 0.0
        root.title(TITLE)
        root.geometry("850x620+120+90")
        root.resizable(False, False)
        root.option_add("*Font", "Arial 16")
        self.heading = tk.Label(root, font=("Arial", 22, "bold"))
        self.heading.pack(pady=(20, 8))
        self.instruction = tk.Label(root, wraplength=760, font=("Arial", 17))
        self.instruction.pack(pady=8)
        self.body = tk.Frame(root)
        self.body.pack(expand=True, fill="both", padx=38, pady=20)
        self.status = tk.Label(root, fg="#a51d24", font=("Arial", 15))
        self.status.pack()
        self.check = tk.Button(root, text="Start suite", width=20, command=self.begin)
        self.check.pack(pady=(6, 22))
        self.heading.config(text="Ten-task desktop benchmark")
        self.instruction.config(text="Click Start suite when ready. Timing begins at task 1.")

    def begin(self):
        self.check.config(text="Check task", command=self.verify)
        self.show()

    def show(self):
        for widget in self.body.winfo_children():
            widget.destroy()
        self.status.config(text="")
        if self.index == self.end:
            self.heading.config(text=f"Finished — {self.successes}/{1 if self.single_task else 10} tasks verified")
            self.instruction.config(text=f"Total: {sum(r['elapsed_s'] for r in self.results):.2f}s")
            self.check.config(state="disabled")
            if self.completion_stop_file:
                self.completion_stop_file.write_text("fixture completed", encoding="utf-8")
            return
        name, prompt = TASKS[self.index]
        self.heading.config(text=f"Task {self.index + 1}/10: {name}")
        self.instruction.config(text=prompt + " Then click Check task.")
        self.attempts = 0
        self.validation = getattr(self, f"task_{self.index + 1}")()
        self.root.update_idletasks()
        self.started = time.perf_counter()
        self.timer = self.root.after(self.task_timeout * 1000, lambda: self.record(False))

    def verify(self):
        self.attempts += 1
        if not self.validation():
            self.status.config(text="Not correct yet. Check the instruction and retry.")
            return
        self.record(True)

    def record(self, success: bool):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.successes += int(success)
        self.results.append({"task": self.index + 1, "name": TASKS[self.index][0],
                             "success": success, "elapsed_s": round(time.perf_counter() - self.started, 3),
                             "failed_checks": self.attempts - int(success), "timed_out": not success})
        self.output.parent.mkdir(parents=True, exist_ok=True)
        self.output.write_text(json.dumps({"runner": self.runner, "completed": self.successes,
                                           "attempted": len(self.results), "task_timeout_s": self.task_timeout,
                                           "single_task": self.single_task,
                                           "tasks": self.results}, indent=2), encoding="utf-8")
        self.index += 1
        self.show()

    def task_1(self):
        value = tk.StringVar()
        for i, (name, color) in enumerate([("NOVA", "#e2a8a8"), ("ORBIT", "#94d59b"), ("COMET", "#aec7e6")]):
            tk.Button(self.body, text=name, bg=color, width=12, height=3,
                      command=lambda n=name: value.set(n)).grid(row=0, column=i, padx=12, pady=70)
        return lambda: value.get() == "ORBIT"

    def task_2(self):
        value = tk.StringVar()
        tk.Entry(self.body, textvariable=value, width=40).pack(pady=70)
        return lambda: value.get() == "Move Weight 2026"

    def task_3(self):
        value = tk.StringVar(value="Select a destination")
        ttk.Combobox(self.body, textvariable=value, values=("Mars", "Venus", "Neptune", "Saturn"),
                     state="readonly", width=28).pack(pady=65)
        return lambda: value.get() == "Neptune"

    def task_4(self):
        states = [tk.BooleanVar() for _ in range(3)]
        for label, state in zip(("Audio", "Video", "Network"), states, strict=True):
            tk.Checkbutton(self.body, text=label, variable=state).pack(anchor="w", padx=160, pady=10)
        return lambda: [s.get() for s in states] == [True, False, True]

    def task_5(self):
        value = tk.StringVar(value="Low")
        for name in ("Low", "Medium", "High"):
            tk.Radiobutton(self.body, text=name, variable=value, value=name).pack(anchor="w", padx=160, pady=10)
        return lambda: value.get() == "High"

    def task_6(self):
        value = tk.StringVar(value="1")
        ttk.Spinbox(self.body, from_=1, to=10, textvariable=value, width=10).pack(pady=65)
        return lambda: value.get() == "7"

    def task_7(self):
        listing = tk.Listbox(self.body, height=7, width=27, exportselection=False)
        for name in ("Ruby", "Emerald", "Topaz", "Sapphire", "Opal", "Quartz"):
            listing.insert("end", name)
        listing.pack(pady=18)
        return lambda: bool(listing.curselection()) and listing.get(listing.curselection()[0]) == "Sapphire"

    def task_8(self):
        listing = tk.Listbox(self.body, height=4, width=24, exportselection=False)
        for name in ("Alpha", "Beta", "Gamma"):
            listing.insert("end", name)
        listing.pack(pady=12)

        def up():
            selection = listing.curselection()
            if not selection or selection[0] == 0:
                return
            i = selection[0]
            value = listing.get(i)
            listing.delete(i)
            listing.insert(i - 1, value)
            listing.selection_set(i - 1)

        tk.Button(self.body, text="Move up", command=up).pack()
        return lambda: listing.get(0, "end") == ("Gamma", "Alpha", "Beta")

    def task_9(self):
        sequence = ["C", "A", "D", "B"]
        current = [0]
        label = tk.Label(self.body, text=f"Click {sequence[0]}", font=("Arial", 20, "bold"))
        label.pack(pady=10)
        buttons = tk.Frame(self.body)
        buttons.pack()

        def click(letter):
            i = current[0]
            if i < len(sequence) and letter == sequence[i]:
                current[0] += 1
                label.config(text="Sequence complete" if current[0] == len(sequence)
                             else f"Click {sequence[current[0]]}")

        for letter in "ABCD":
            tk.Button(buttons, text=letter, command=lambda v=letter: click(v),
                      width=8, height=2).pack(side="left", padx=8)
        return lambda: current[0] == len(sequence)

    def task_10(self):
        name = tk.StringVar()
        region = tk.StringVar(value="East")
        priority = tk.StringVar(value="Low")
        notify = tk.BooleanVar()
        for i, (label, widget) in enumerate([
            ("Name", tk.Entry(self.body, textvariable=name, width=24)),
            ("Region", ttk.Combobox(self.body, textvariable=region, values=("East", "West"), state="readonly")),
            ("Priority", ttk.Combobox(self.body, textvariable=priority, values=("Low", "High"), state="readonly")),
            ("Notify", tk.Checkbutton(self.body, text="Enable", variable=notify)),
        ]):
            tk.Label(self.body, text=label).grid(row=i, column=0, padx=40, pady=12, sticky="e")
            widget.grid(row=i, column=1, pady=12, sticky="w")
        return lambda: (name.get(), region.get(), priority.get(), notify.get()) == ("Riley", "West", "High", True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runner", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--title", default=TITLE)
    parser.add_argument("--task-timeout", type=int, default=60)
    parser.add_argument("--single-task", type=int, choices=range(1, 11))
    parser.add_argument("--completion-stop-file", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh output path so existing results are preserved")
    if args.completion_stop_file and args.completion_stop_file.exists():
        parser.error("Choose a fresh completion stop file")
    if not 10 <= args.task_timeout <= 120:
        parser.error("task-timeout must be 10–120 seconds")
    root = tk.Tk()
    Suite(root, args.runner, args.output, args.task_timeout, args.single_task, args.completion_stop_file)
    root.title(args.title)
    root.mainloop()


if __name__ == "__main__":
    main()
