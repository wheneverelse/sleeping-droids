# Offline frame analysis

Use [harbour_frames.py](../_tools/harbour_frames.py) from the workspace root with Python 3.9+ and saved inputs only. Each command reads one artifact and prints a summary. Keep all raw inputs private under .local. Example names below describe independent inputs. Only the historical profile was available here.

```sh
python3 -B _tools/harbour_frames.py profile .local/launch2-profile.txt
python3 -B _tools/harbour_frames.py reports .local/harbour-reports.json --tail 10
python3 -B _tools/harbour_frames.py presents .local/latency.txt
```

- **Profile** reads the Rexauto profile.txt layout. Thread CPU uses one core as denominator. Identical truncated thread names stay separate. Module and function percentages are aggregate sampled program counters across threads. The host checks runnable state before signalling, which can race a sleep. A sampled sleep symbol cannot measure time blocked. The host lists only the top 60 functions. Missing symbols are unreported. The reported drop counter is cumulative. The [host patch](../02-recomp/native.patch) moves profiler start after environment parsing. A saved profile may be stale.
- **Reports** accepts a [schema 1 export](../03-reports/CONTEXT.md). Exact duplicates collapse. Each distinct entry keeps its original index. Choose a tail of 1-120 samples known to cover one scene. Weighted FPS is sum(fps × ms) / known ms. Missing FPS breaks zero runs and never counts as zero. The 54 FPS split is a 90% screening threshold for the 60 target. It will flag intentional lower caps. CPU is process load across cores, GPU is a device busy reading. Medians give each available sample one vote. [Session.java](../01-launcher/java/com/rexauto/port/Session.java) uses elapsed intervals around one second long. Sample end zero is the last sample boundary, which may precede the mark. Never derive frame percentiles or join to trace timestamps using report save time.
- **Presents** accepts a single chronological SurfaceView latency snapshot, refresh period in ns followed by three integer columns per row, desired, actual, ready in ns. The printed summary from measure.py lacks those rows. Empty, pending and duplicate actual timestamps are excluded. Conflicting duplicate ready times become unavailable. Percentiles use nearest rank. The >25 ms and >50 ms counts flag gaps at a 60 FPS target, independent of the panel rate. Gap 1 is between the first two valid distinct presents. Compare ready coverage, counts ready by the previous present, and median time until ready in each group. For the three worst gaps the split is clipped to that interval. A ready timestamp outside (0, actual] yields N/A. This measures overlap, not isolated GPU time. A snapshot can include old frames or miss intervals. Confirm its layer, scene and duration.

## Optional thread overlap

Run [harbour_states.sql](../_tools/harbour_states.sql) in a local Perfetto Trace Processor on a saved trace covering the same game process and interval. Export the result as CSV with header upid,utid,thread,ts,dur,state. Open-ended states are excluded. Confirm the process matches [the game activity](../01-launcher/AndroidManifest.xml). Determine the signed offset from paired clock snapshots for this boot and interval. Set OFFSET_NS to trace time minus SurfaceFlinger time in nanoseconds. Use zero only for verified shared clocks. If alignment is unknown or varies across suspend, omit this step.

```sh
python3 -B _tools/harbour_frames.py presents .local/latency.txt --states .local/states.csv --offset-ns "${OFFSET_NS:?verified offset required}"
```

For the longest gap only, intersect half-open state intervals with the shifted gap. Read running as scheduled CPU, R/R+ as ready to run, S as interruptible sleep and D as uninterruptible sleep. Uncovered time remains unknown. The tool lists eight threads by running plus runnable time and any remaining main, SDL and GPU command threads. Other names are masked or grouped by prefix and distinguished by unique thread ID. Different threads overlap. Never sum their milliseconds into a frame duration. The tool rejects disjoint or ambiguous process coverage but cannot detect an incorrect offset that still intersects the trace. Work queued earlier can cause a later gap.

## Verification on 24 December 2026

```sh
python3 -B -m unittest discover -s _tools -p 'test_*.py' -v
```

12 tests passed, including [nine new tests](../_tools/test_harbour_frames.py). Synthetic data covers nullable readings, weighting, duplicate records, invalid input, a 100 ms interval split into 80 ms before ready and 20 ms after, clock shifting, process selection and interval clipping. The SQL ran in memory on SQLite tables matching the required Perfetto columns. No actual Perfetto engine, saved scheduling trace, post-fix export or SurfaceFlinger snapshot was available. The profile command also ran on the real pre-fix file. See [reviewed findings](I-003.md).
