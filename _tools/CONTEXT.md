# Local utilities

From the root use [stage.sh](stage.sh) to copy launcher sources, or [launcher.sh](launcher.sh) to stage and assemble after a native build. [measure.py](measure.py) measures Android SurfaceFlinger intervals via adb. [triage.py](triage.py) summarizes [private exports](../03-reports/CONTEXT.md).

## Check

Verify build success and the package on device. For analysis run the Python tests and confirm unavailable metrics stay unavailable.

## Frame analysis

Run `python3 _tools/harbour_frames.py --help` for the [offline analyzer](harbour_frames.py). It can inspect a local report export, native profile, or saved SurfaceFlinger latency rows. Use [the scheduling query](harbour_states.sql) for a matching local Perfetto trace. Run `python3 -m unittest discover -s _tools` after changes. Keep traces and raw input files under .local.

[Capture cost](capture_cost.py) samples a running Harbour game PID and one BLAST layer into .local. [Frame cost](frame_cost.py) compares complete swap intervals with the display window. See [I-006](../05-investigations/I-006.md) for diagnostic builds and verification.

For matched Odin CPU and GPU data run `python3 -B _tools/odin_usage.py --seconds 31` alongside a 32 s timing window. Replay with `--replay .local/usage-RUN.txt` using the actual filename. See [I-007](../05-investigations/I-007.md) for units and [I-009](../05-investigations/I-009.md) for phase timing. Under 30% sampled load alone establishes neither frame pacing nor fan speed.

Add `--conditions` when comparing Pulse targets or cold and warm runs. This samples KGSL gpuclk and Android thermal status alongside usage. Replay recognizes both file formats. Allow extra time for the thermal service call per sample and compare durations. Linux /proc/uptime includes suspend time. Do not join it directly to the monotonic BLAST clock without a measured offset. A point sample can miss clock transitions. Do not infer watts or thermal throttling from clock frequency alone.

[Width analysis](width_cost.py) takes a private HarbourWidth log from one game PID and a matching latency.txt from capture_cost. It summarizes one width over complete first-request intervals. Follow [I-009](../05-investigations/I-009.md) for units and limitations.

For a non-instrumented release use `python3 -B _tools/capture_cost.py --display-only --seconds 32`. This still validates the game PID, SurfaceView layer and overlapping timestamp history. No logcat process or timing property is needed. It cannot establish guest rate or unique game frames.

For [I-010](../05-investigations/I-010.md) run `python3 -B _tools/submit_cost.py .local/cost-RUN` on a submit30 or reset30 capture. Each complete swap needs matching phase and submission records. The presenter guest count tracks output progress and may differ from both display and command rates.

[Finish a disposable benchmark](finish_bench.py) runs matched samplers and force-stops the test package. Read [the shutdown conditions](../05-investigations/pulse-drivers.md) first.

For [I-011](../05-investigations/I-011.md), use `python3 -B _tools/gpu_spans.py .local/cost-RUN/cost.log .local/cost-RUN/latency.txt`. Match one game PID and one display window. The tool reports overlapping GPU spans and queue results when available. Run `finish_bench.py --seconds 32 --gpu --stop-after` only in a disposable diagnostic session. It force-stops the game even if capture fails.

For [I-013](../05-investigations/I-013.md), run `python3 -B _tools/paint_cost.py .local/paint.log .local/cost-RUN/latency.txt` with the full PID-filtered HarbourPaint log. Capture before the first display snapshot and stop after the final snapshot. Keep depth constant for each measured window.

[Custom driver APK check](driver_check.py) inspects packaging offline. See [the comparison plan](../05-investigations/pulse-drivers.md).

[Paired GPU slots](driver_pairs.py) compares two complete driver captures using the [I-015 protocol](../05-investigations/I-015.md).

[GPU segments](gpu_slices.py) analyzes the matched [I-016](../05-investigations/I-016.md) log and display window.

[Transfer intervals](gpu_pairs.py) checks ordinal coverage on the [I-018](../05-investigations/I-018.md) dock workload.

[GPU pass attribution](gpu_passmap.py) analyzes the rotating timestamps in [I-020](../05-investigations/I-020.md).

[Private shader trial](shader_trial.py) prepares local diagnostic inputs for [I-023](../05-investigations/I-023.md).

[GPU window comparison](gpu_compare.py) matches ordinary third submissions for [I-023](../05-investigations/I-023.md).
