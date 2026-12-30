# Qwen4 + Open Eyes vs OpenAI + Skydive

## Actual deployment

The tested local AI node serves `qwen4-35b-a3b` over an OpenAI-compatible HTTP API.
Use your own trusted endpoint; `http://127.0.0.1:8085/v1` is an example.
Four Tesla P100 16 GB GPUs were present. The model successfully identified
a synthetic solid red PNG in 1.43 seconds. This establishes that this
specific deployment accepts image input, not general GUI task accuracy.

The new `open-eyes local-agent` command sends window-cropped screenshots
and optionally numbered visible OCR labels through the local API, parses a strict JSON action,
and invokes the Open Eyes native pointer/keyboard backend. It uses structured JSON and the
deployed model's non-thinking mode. It is a bounded request/observe/act loop,
not yet continuous multimodal inference or voice parity.

Only explicitly selected foreground Windows windows are supported. Same-process captionless
native menu popups are allowed, while unrelated windows are rejected. Window
and cursor changes invalidate the pending action and pause the controller. Once the same authorized window is foreground and the cursor is stable for 500 ms, it observes a new frame and replans. It never steals focus. The default recovery timeout is 20 seconds; use --resume-seconds 0 for strict stop mode. Escape remains an emergency stop checked between calls. Shell, service and arbitrary tool commands are not exposed to the model.
No screenshots are saved by this controller. The model server/client may retain
requests according to their respective configuration. Stale frames are rejected and repeated
unchanged actions are suppressed. HTTP is unencrypted;
use the trusted private network (or TLS) and select a nonsensitive test window.

## Run the same test against both systems

Start a new benchmark fixture for each run, with a unique output file:

```powershell
python benchmarks/ten_task_suite.py --runner Qwen4-OpenEyes --output qwen.json --completion-stop-file qwen.stop
```

Foreground the fixture. With Open Eyes installed, launch the controller from
a background/hidden PowerShell or another desktop so the terminal does not
steal focus. No other window may be controlled. For a controlled comparison, avoid user assistance. In normal use incidental cursor motion is recoverable; switching windows pauses until the original window returns. Sustained interactions stop the controller after its recovery timeout.

```powershell
open-eyes local-agent --base-url http://127.0.0.1:8085/v1 --model qwen4-35b-a3b --window "Open Eyes vs Skydive - Ten Task Suite" --task "Attempt all ten GUI tasks in order. Click Start suite, follow visible task instructions, Check task after each, and return done only when Finished is displayed. Do not access other windows." --seconds 660 --stop-file qwen.stop --log-file qwen.log
```

For Skydive, close the first fixture and launch a new one:

```powershell
python benchmarks/ten_task_suite.py --runner OpenAI-Skydive --output skydive.json
```

Use the same task prompt in Skydive. No terminal, code, DOM, fixture source inspection,
clipboard data, direct APIs, or other interaction paths are permitted in
either trial. Native GUI keyboard shortcuts within the fixture are allowed. OCR is computed
only from the screenshot; for a strictly raw-image comparison, pass `--vision-only` to Open Eyes.
The verifier, not the model, scores completion.

| # | Task | Objective success |
|---|---|---|
| 1 | Visual target | ORBIT selected |
| 2 | Text entry | Exact text matches |
| 3 | Dropdown | Neptune selected |
| 4 | Multi-checkbox | Audio and Network only |
| 5 | Radio choice | High selected |
| 6 | Numeric input | Quantity 7 |
| 7 | List selection | Sapphire selected |
| 8 | Ordering | Gamma, Alpha, Beta |
| 9 | Dynamic sequence | Four target clicks in order |
| 10 | Multi-field form | Riley, West, High, Notify |

The app writes JSON immediately after every independently verified task or 60-second timeout. A timeout advances to the next task, so one blocker cannot prevent all ten from being attempted.
Each task records elapsed seconds and failed verification attempts. The
timer starts after Start suite, not at application launch. A task not
verified before the time limit is incomplete, regardless of model claims.
Track total verified count, elapsed wall-clock time until stop (including
failed and incomplete actions), successful task times, and failed checks.
Use the same resolution, task text, per-task time limit (60s) and no user assistance.
Repeat at least five paired trials, alternating order; report all attempts.
This small custom benchmark does not establish OSWorld or commercial parity.

## Development evidence, December 30, 2026

The full Windows regression suite passed **171 tests**, with 5 skips and
12 passing subtests. These are code tests, not GUI benchmark task scores.

| Trial | Independent result | Notes |
|---|---|---|
| Initial vision-only | 2 verified; interrupted at task 3 | Dropdown loop exposed |
| Guarded hybrid | 9/10 | Task 10 timed out |
| Geometry-aware popup | 9/10 | Task 10 passed in 39.67 s; numeric input timed out |
| Field-fill diagnostic | 1/1 | Numeric input passed in 7.278 s |
| Field-fill full attempt | 7 verified; interrupted before task 8 | Numeric passed in 7.64 s; takeover guard stopped the session |

| Cursor-recovery stress trial | **10/10; 0 failed checks** | 169.08 s elapsed; 12-pixel cursor displacement during inference; paused and resumed, then finished all tasks |

The cursor-recovery build independently verified all ten tasks in one live stress trial.
No Skydive task completion result has been captured yet. This demonstrates local
GUI capability and interruption recovery, not comparative parity. A complete matched
run remains required before publishing comparative performance claims.

Compare saved full-suite results without inventing missing scores:

```powershell
python benchmarks/compare_trials.py qwen.json skydive.json --output comparison.json
```
