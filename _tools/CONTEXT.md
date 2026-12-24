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

For [I-034](../05-investigations/I-034.md), generate the guarded loaders in a private loader30 build, check synthetic output with the standalone Vulkan verifier and analyze the nine windows with `python3 -B _tools/loader_matrix.py COST_FOLDER SELECTION_LOG`. Keep the device-side comparison separate from timing.

For [I-033](../05-investigations/I-033.md), run `python3 -B _tools/gpu_texture.py COST_FOLDER SELECTION_LOG` with texture30 in shaders-only mode. Resolve coverage measures the declared byte extent, not pixel equality.

For [I-032](../05-investigations/I-032.md), use `python3 -B _tools/gpu_gaps.py COST_FOLDER SELECTION_LOG` with gaps30 and the shaders-only mode. The reported intervals include synchronization and may contain several different commands.

For [I-031](../05-investigations/I-031.md), the index30 and matrix30 development builds support `python3 -B _tools/gpu_experiment.py off|shaders|index|both|cycle` (choose one mode). Analyze cycle with `python3 -B _tools/gpu_matrix.py COST_FOLDER SELECTION_LOG`. Verify actual shader selection and copy counts before comparing. Clear the test properties after use.

For [I-030](../05-investigations/I-030.md), run `python3 -B _tools/index_trial.py .local/cost-RUN PATH_TO_SELECTION_LOG` after the off/on/off dock comparison and on-route run. Keep both inputs private.

For [I-026](../05-investigations/I-026.md), run `python3 -B _tools/upload_origins.py .local/cost-RUN` on an origins30 GPU capture. Check the per-source totals across all complete frames before comparing individual submission slots.

For [I-011](../05-investigations/I-011.md), use `python3 -B _tools/gpu_spans.py .local/cost-RUN/cost.log .local/cost-RUN/latency.txt`. Match one game PID and one display window. The tool reports overlapping GPU spans and queue results when available. Run `finish_bench.py --seconds 32 --gpu --stop-after` only in a disposable diagnostic session. It force-stops the game even if capture fails.

For [I-013](../05-investigations/I-013.md), run `python3 -B _tools/paint_cost.py .local/paint.log .local/cost-RUN/latency.txt` with the full PID-filtered HarbourPaint log. Capture before the first display snapshot and stop after the final snapshot. Keep depth constant for each measured window.

[Custom driver APK check](driver_check.py) inspects packaging offline. See [the comparison plan](../05-investigations/pulse-drivers.md).

[Paired GPU slots](driver_pairs.py) compares two complete driver captures using the [I-015 protocol](../05-investigations/I-015.md).

[GPU segments](gpu_slices.py) analyzes the matched [I-016](../05-investigations/I-016.md) log and display window.

[Transfer intervals](gpu_pairs.py) checks ordinal coverage on the [I-018](../05-investigations/I-018.md) dock workload.

[GPU pass attribution](gpu_passmap.py) analyzes the rotating timestamps in [I-020](../05-investigations/I-020.md).

[Private shader trial](shader_trial.py) prepares local diagnostic inputs for [I-023](../05-investigations/I-023.md).

[GPU window comparison](gpu_compare.py) matches ordinary third submissions for [I-023](../05-investigations/I-023.md).

For [I-035](../05-investigations/I-035.md), use [generate_direct_loader.py](generate_direct_loader.py) for the private direct30 shader and [direct_matrix.py](direct_matrix.py) for the five alternating dock windows.

For [I-036](../05-investigations/I-036.md), [generate_direct64.py](generate_direct64.py) adds the RGBA16 loader to wide30. Use [direct_matrix.py](direct_matrix.py) with `--wide` to compare each format and the combination in both orders.

For [I-037](../05-investigations/I-037.md), use [resolve_trace.py](resolve_trace.py) on one continuous HarbourResolve observation at a time.

For [I-038](../05-investigations/I-038.md), [fused_matrix.py](fused_matrix.py) compares a single fused lighting dispatch with the normal dump and resolve. Both I-036 loaders stay enabled.

For [I-039](../05-investigations/I-039.md), use [fused_matrix.py](fused_matrix.py) with `--rgba8` for the five RGBA8 windows. The 60 FPS manual observation and 30 FPS return are documented separately from shader timings in the same record.

For [I-040](../05-investigations/I-040.md) use the same RGBA8 comparison and run [issue_timing.py](issue_timing.py) on the cost folder for command thread CPU and wall time by submission.

For [I-041](../05-investigations/I-041.md) use [draw_cpu.py](draw_cpu.py) on a drawplay cost capture with alternating sampling windows. Keep the RGBA8 switch off throughout.

[range_trial.py](range_trial.py) generates the two private C++ function bodies for [I-042](../05-investigations/I-042.md) from the local SDK.

[range_matrix.py](range_matrix.py) compares single ranges and vertex batching in [I-043](../05-investigations/I-043.md) using seven stationary windows.

Run `bash _tools/check_range_pages.sh` for the [I-044 page coverage checks](../05-investigations/I-044.md). Use `--single` with range_matrix.py for the shorter I-043 replay.

For the [I-044 device comparison](../05-investigations/I-044.md), run `python3 -B _tools/range_matrix.py COST_FOLDER --pages` with the seven-window pageplay sequence.

Use `--pair` for the shorter mode 1 vs 4 repeat of [I-044](../05-investigations/I-044.md). Forward and reverse matches reuse the same frames.

Use [route_memory.py](route_memory.py) with `--late` for [moving memory and GPU samples](../05-investigations/I-045.md). [route_sensors.sh](route_sensors.sh), [route_thread.sh](route_thread.sh) and [route_clocks.py](route_clocks.py) distinguish CPU clusters and GPU clocks. [opening_cost.py](opening_cost.py) isolates the [skyline](../05-investigations/I-046.md) from loading and the following shot.

Use [opening_focus.py](opening_focus.py) with `--passes` to check [opening memory timings and late GPU passes](../05-investigations/I-047.md) from focusplay.

[Opening comparisons](../05-investigations/I-048.md) use `opening_focus.py TRIAL --control BASE --passes` for draw-matched frame timing and late GPU samples.

For [segment 8 pass and dispatch groups](../05-investigations/I-049.md) run `opening_focus.py COST_FOLDER --passes` on an eightplay capture. It selects [gpu_eight.py](gpu_eight.py) automatically.

For [I-050](../05-investigations/I-050.md), [I-051](../05-investigations/I-051.md) and [I-052](../05-investigations/I-052.md) run [opening_focus.py](opening_focus.py) with `--passes` and the matching mode flags. Compare to a complete run using `--control`.

Use [opening_retry.py](opening_retry.py) to compare adjacent trial and control frames in a [retryplay capture](../05-investigations/I-053.md).

Use [gpu_loads8.py](gpu_loads8.py) for [texture refresh causes](../05-investigations/I-054.md) and [gpu_depth8.py](gpu_depth8.py) for [direct depth comparisons](../05-investigations/I-055.md). Match the recorded plan and supply the sensor directory. The stationary route requires `--dock`.

For [depth writes](../05-investigations/I-056.md), use `gpu_depth8.py --producer` with the loader fixed on. [Opening jitter](opening_jitter.py) compares adjacent ordinary frames and reports [blocked and runnable time](../05-investigations/I-057.md) when available. [Opening cost](opening_cost.py) aligns online CPU masks with each scene.

Use [opening_focus.py](opening_focus.py) for the [page neighbourhood counts](../05-investigations/I-058.md) and [opening_guard.py](opening_guard.py) for [early notification trials](../05-investigations/I-059.md).

Use [gpu_nine.py](gpu_nine.py) for [moving colour and depth trials](../05-investigations/I-060.md) and [gpu_passmap.py](gpu_passmap.py) with `--rank-nine` for [phase-balanced shader costs](../05-investigations/I-061.md).

Use [layer_check.py](layer_check.py) to validate [texture comparison logs](../05-investigations/I-062.md).

Use [gpu_edges.py](gpu_edges.py) to rank [GPU pass transitions](../05-investigations/I-063.md) across submissions.

Use [gpu_hotindex.py](gpu_hotindex.py) for [targeted private index comparisons](../05-investigations/I-064.md).

Use [gpu_hotindex.py](gpu_hotindex.py) with `--ready` to validate [vertex readiness counters](../05-investigations/I-065.md).

Use [gpu_combined.py](gpu_combined.py) to check [colour and selective upload effects](../05-investigations/I-066.md) in the same session.

Use [gpu_display.py](gpu_display.py) for [720p display texture trials](../05-investigations/I-067.md).

Use [screen_transfers.py](screen_transfers.py) and [gpu_display.py](gpu_display.py) with the [direct display write protocol](../05-investigations/I-068.md).

Use [gpu_depth_pair.py](gpu_depth_pair.py) for the [paired depth comparison](../05-investigations/I-069.md).

Use [gpu_rank9.py](gpu_rank9.py) to [rank late passes](../05-investigations/I-070.md) and [issue_stalls.py](issue_stalls.py) to compare command issue intervals within a display window.

Use [route_window.py](route_window.py) inside the [quick, half or full harness](../05-investigations/I-072.md) after menu confirmation.

Use [gpu_late.py](gpu_late.py) for [late draw dependencies](../05-investigations/I-073.md).

Use [gpu_overlap.py](gpu_overlap.py) for the [vertex destination overlap check](../05-investigations/I-074.md).

Use [gpu_packet.py](gpu_packet.py) for [adjacent draw commands](../05-investigations/I-075.md) and [gpu_shader_counts.py](gpu_shader_counts.py) with `--vertex` for preceding vertex fetches.

Use [gpu_fetch_bounds.py](gpu_fetch_bounds.py) for [vertex read bounds](../05-investigations/I-076.md) and [gpu_merge.py](gpu_merge.py) for [the alternating merge trial](../05-investigations/I-077.md).

Use [gpu_dip.py](gpu_dip.py) for [clock drops during movement](../05-investigations/I-078.md).

Use [gpu_seven.py](gpu_seven.py) for [segment seven costs](../05-investigations/I-079.md).

Use [gpu_depth_pair.py](gpu_depth_pair.py) with the [reverse schedule](../05-investigations/I-080.md) or [gpu_vector.py](gpu_vector.py) for [vector stores](../05-investigations/I-081.md).

[Command thread placement](route_placement.py) and [dock colour comparison](dock_colour.py) support the [fixed build check](../05-investigations/I-083.md).

[Fixed CPU comparison](fixed_cost.py) and [native-size lamp check](dock_lamp.py) support [I-084](../05-investigations/I-084.md).

Use [watch_cost.py](watch_cost.py) with separate control and trial processes for the [fixed notification experiment](../05-investigations/I-085.md).
Use [placement_recovery.py](placement_recovery.py) with the cost and sensor folders to audit [temporary CPU moves](../05-investigations/I-086.md).

Use [poll_cost.py](poll_cost.py) on the 30 second opening trace to compare [wait policies](../05-investigations/I-087.md).

Use [owner_cost.py](owner_cost.py) for [I-088](../05-investigations/I-088.md) to separate work observed during memory callback phases.

Use [gpu_vector.py](gpu_vector.py) modes 4 and 5 for [incremental vector stores](../05-investigations/I-089.md) and mode 6 for [guest address order](../05-investigations/I-090.md). The latter uses [verify_vector.sh](verify_vector.sh) with the linear argument.

Use [response_cost.py](response_cost.py) for [movement onset and temporary command placement](../05-investigations/I-091.md). Omit the mode for historical captures.

## Public Android builds

[release.sh](release.sh) builds publicplay, signs the public package and checks alignment, signatures, managed drivers and [native package markers](public_check.py). Use the private signing directory through SIGNING_DIR. Verify the certificate against the last release and test an upgrade before publishing. See [I-092](../05-investigations/I-092.md).
