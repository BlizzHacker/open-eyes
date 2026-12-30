# Open Eyes realtime comparison

Target: OpenAI Skydive, not the similarly named cloud-agent product.
Reference: [OpenAI's December 14, 2026 announcement](https://openai.com/index/meet-skydive/).
OpenAI reports 17x/26x reaction-time speedups against its previous computer-use
implementation, and ~2 minutes vs ~11 minutes per OSWorld 2.1 task. Those are
vendor-reported relative results, not comparable to a desktop capture microbenchmark.

| Capability | Skydive (published) | Open Eyes (this branch) |
|---|---|---|
| Windows/macOS desktop input | Yes | Native pointer, keyboard, accessibility, OCR; Linux X11 also supported |
| Screen observation | Continuous video directly to model | Existing screenshots plus leased latest-frame MCP observation (pull, primary monitor) |
| Text interaction | Yes | Via MCP host (Hermes, Open WebUI, etc.) |
| Voice streaming into model | Yes | Host-dependent; not implemented in Open Eyes |
| Annotation and on-screen indicator | Graphics and text overlay | Existing cursor overlay and screenshot annotations; not equivalent |
| Stop/takeover | User priority and immediate stop | Cooperative stop for batches and observation; no universal input-event preemption |
| Action safety | Realtime safety stack | Existing ops permission policy, input validation, bounded batches; no equivalent model-level safety stack |
| Local deployment, model choice | ChatGPT product | Apache-2.0, local MCP, compatible host/model choice |
| Homelab operations | Not established from announcement | SSH, Proxmox, service APIs, files and shell |
| End-to-end speed/accuracy | Published OSWorld results | Not yet measured on OSWorld; local trial below |

## Realtime tools

- `live_start(fps=8, duration_seconds=60)`: explicit short-lived lease; max 15 FPS / 300 s.
- `live_frame(lease, after_sequence, timeout_ms)`: newest available JPEG and sequence,
  dimensions, age and capture duration; asynchronous bounded long polling.
  Intermediate frames are dropped. Images are held only in the most recent frame in
  memory by this producer; the MCP client may retain received frames. No disk saves
  by this producer. Use a conventional screenshot or accessibility for input targeting.
- `live_stop(lease)`: stop publishing and discard the cached frame. In-flight
  capture may finish; it is not published after stopping.
- `batch_actions(actions, timeout=120)`: validate the entire list before dispatch;
  max 50 steps, bounded waits, explicit paste support, final screenshot.
- `stop_batch()`: prevents subsequent batch steps. A native input call already started
  can complete. Cancellation is not a global stop for all desktop tools.

The producer does not itself stream tokens into a model. A client must poll
live_frame and pass images to inference. No client integration or voice parity claimed.

## Evidence (December 30, 2026)

Local Windows Python 3.12: seven headless regression tests passed for
frame ordering, lease validation, expiration, capture errors, stop/discard,
concurrent batch rejection, deadlines and order. Syntax checks passed.

Real primary desktop capture experiment, 1920x1080 source, Pillow ImageGrab,
resize to 1280px, JPEG 80 and base64, using LiveFrames at a target 15 FPS:

| Metric | Observed |
|---|---:|
| Frames | 30 |
| Elapsed | 2.391 s |
| Effective delivered frames/s | 12.55 |
| Median capture/encode | 63 ms |
| p95 capture/encode | 79 ms |
| Median base64 payload | 170132 bytes |

This is a local observation-layer experiment using Pillow, not the complete MCP
capture backend, model inference, action timing or Skydive. No screen images were
saved by the experiment. Full repository CI and native MCP integration still required.

## Reproducible end-to-end same-PC trial

Run `python benchmarks/desktop_trial.py` on the same desktop for both operators.
Use an otherwise quiet session, same resolution and fixed model setting. For each
operator, run at least five trials alternating order, resetting each time.

Identical prompt:
> On the Open Eyes Desktop Benchmark, click Start / Reset, then click the
> requested letter on each round until Finished. Only interact with this fixture.
> Read the final elapsed time and misses. Do not use shell, code, APIs or inspect
> the fixture's source.

Record the runner, model, version, trial time, wrong clicks, median and maximum
reaction, completion count, and failures. Save JSON with the fixture. This measures
visual/interaction loop (not general desktop task skill). Report paired medians
and success rates; for wider claims run OSWorld 2.1 using equal tasks/conditions.

## Release gates for Skydive-class claims

1. Complete same-PC five-run paired reaction trial, no scripted shortcuts.
2. Native continuous frame consumption by a model host, with bounded latency.
3. Global user-priority stop and a local emergency stop for input, including all
   action paths; review-required high-impact actions; do not bypass UAC.
4. Live audio/voice, interactive overlays, and a clear permission UX.
5. Repeatable OSWorld 2.1 success and latency results against a disclosed baseline;
   publish unedited results and confidence intervals, not unsupported equivalence.
