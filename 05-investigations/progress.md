# Harbour performance log for handover

24 December 2026, UTC. Odin 3 Portal, 16 GB. Current priority is smooth 30 FPS first. Defer comparisons with 60 until 30 passes. Preserve original saves, launch preferences, device mode and credentials. Do not commit or upload captures, logs, builds, keys or game data.

| When | Observation and decision | Evidence for the next investigator |
| --- | --- | --- |
| Earlier work | Sub-millisecond fix took the two IO threads below 1% in prior tests. Gameplay still lagged. Keep launch2 in historical context. | [I-003](I-003.md), [research](../knowledge/harbour-performance.md) |
| 03:25 | The first log was empty even with timing in the APK. WARN was filtered. ERROR-tagged diagnostic rows and a build marker made a missing capture distinguishable from zero measured calls. | [I-006](I-006.md) |
| 03:31 | The opening scene delivered about one frame each second. Buffers were late. CPU time on the graphics command thread was small compared with the delay. The expected query and readback stalls were absent. | Private bench/intro-before.txt under .local |
| 03:33 | Looked for shared locks. An ordinary write watch could rebuild the process memory map while holding the global lock. The new path checks the existing watch bit on the exact alias. The first paired build proved both branches could run in one session. | [I-007](I-007.md) |
| 03:35 | Leaving and returning to Harbour produced a black view. The game continued submitting swaps. Vulkan logged a failed buffer dequeue with error -19. Relaunch restored the picture. Excluded these frames. | Private bench/resume.log. Recheck Android native window recreation on resume separately. |
| 03:37 to 03:40 | Kept short video takes separate from timed captures. The first moving comparison changed the amount of visible work. Repeated the switch standing by the tyres, with a much closer workload. The gain held, 0.52 to 5.99 presented FPS. | [Run table](I-007.md). Original videos Harbour-01-intro, Harbour-02-white-clipping and Harbour-03-naz-switch in the owner's OBS Bin. In take 03, the first few seconds use the old path. The external FPS strip is misleading. |
| 03:41 to 03:43 | Profiling the two busiest host threads exposed SDL event polling at almost one core. The sample build was force-stopped by the launcher partway through and restarted. Exclude the interrupted run from performance comparisons. | Private bench/profile-intro.txt. The sampler restricts SIGPROF to two names, not an all-thread CPU distribution. |
| 03:47 | A separate 30 cap and SDL event wait change reduced wasted CPU. On the dock, 5.88 FPS, 20.36% process CPU and 34.90% mean sampled GPU busy. Lower utilization does not make the game smooth. | [I-007](I-007.md), private bench/naz30.txt |
| 03:50 | Copied and byte-checked three existing clips to the WD drive. Keep game archives and raw logs private. Delegate SignalLoft development independently. | The clips are evidence of the problem and testing process. None demonstrate a finished port. |
| 03:54 | Split the shared-memory wait from Vulkan command replay in the 30-only diagnostic. Keep the image defect open in parallel. | [I-009](I-009.md), [white clipping and textures](I-008.md) |
| 03:57 | Roughly 7,350 shared-memory range requests and 1,270 uploads per swap. Lock acquisition p50 52.95 ms, replay p50 24.36 ms. Vulkan queue acquisition plus submit p50 0.21 ms. | [I-009](I-009.md). The cost is before queue submission. |
| 03:59 | Triggering recording while Harbour was running reproduced the black surface after Android screen consent. Recorded Pulse once and left its AutoTDP target 60, Balanced 12.5 W untouched. The test process ran at a requested cap of 30. | First SignalLoft take, near 25 s. Prefer the separate Harbour-Pulse.png for the edit. |
| 04:00 | Starting SignalLoft before opening the game preserved the picture. The second take shows the launcher, logo, raid and dock. The launcher displays the saved limit. The process-only override is verified in HarbourProbe. | WD take with the (1) suffix. Use the actual display measurements instead of the Pulse overlay. |
| 04:03 to 04:05 | With the game capped at 30, the dock measured 6.80 FPS during full-screen recording and 6.90 after stopping. Treat the second number as the uninstrumented control. | [I-009](I-009.md). The working SignalLoft take reaches Follow Naz around 03:04. |
| 04:06 to 04:09 | Split allocation validation from fault rechecks. Tiny allocation checks went quiet. The protection lookup rebuilt all process mappings 384 times in 19.8 s during gameplay. | [Maps diagnostic](I-009-maps.patch). Avoid changing allocation semantics. |
| 04:11 | Tested reading just the mapping for the protection recheck. The same process can switch back to the full snapshot. | [Test harness](../_tools/test_mapping_lookup.py). Intro footage alone cannot establish gameplay speed. |
| 04:14 to 04:16 | Same dock, targeted mapping lookup, original lookup, targeted again. 13.81, 6.54, 13.71 presented FPS. Median wait fell from 53 ms to about 5 ms, while GPU busy rose to roughly 75%. Retain the lookup. | [I-009](I-009.md). Almost identical draw counts. The right-hand region stayed over 94% white in all three screenshots. |
| 04:19 to 04:21 | A smaller invalidation range looked promising. It cut upload traffic but increased CPU callbacks, costing frame time. At 64, 16, 1 and 64 pages respectively, the dock ran at 13.52, 13.49, 11.02 and 13.59 FPS. Keep the existing width. | [Width test](I-009.md), private span-a64 through span-d64. Same position throughout. |
| 04:24 | With timing probes and recording off, the 30-capped dock reached 13.96 presentations per second, up from 6.90 in the previous release-path check. GPU busy averaged 75.07%. The washed-out background persists. | [Final 30 check](I-009.md#final-30-fps-release-path-check). No fan reading. Defer 60. |
| 04:25 | Closed Harbour and installed the plain release in place. Restored original data and verified save, options, game root, preference and APK hashes. Removed disposable data. Checked trace properties empty, both Harbour processes absent and screen projection inactive. Disconnected the dedicated test adb server. | Plain build follows the saved preference on next launch. Test again with check30 for a process-only cap. |

## Continuing the investigation

Start with [submission and replay](I-009.md#next-measurements). [Image recovery](I-008.md) tracks clipping, materials and how to exclude black frames after a surface change. The latest warm stationary run is a speed improvement, still short of smooth 30. Preserve that distinction in the video. Video timecodes and capture caveats are in the private footage notes under .local. The working 1080p take is Harbour-04-dock (1).mp4. It predates the targeted lookup. Use Harbour-Pulse.png for the one-frame settings insert. No footage of the final timed window.

Verification included 38 passing Python and native harness tests, shell syntax, patch replay and reversal, Android release builds and matching signing certificates. The release had the three retained runtime changes and no I-009 diagnostic switches. No change to credentials or user launch settings.

## Submission follow-up

| UTC | Event | Evidence |
| --- | --- | --- |
| 04:40 | The 30-capped dock produced 14.08 guest outputs and 14.07 presentations per second. Resetting previously submitted Vulkan command pools cost 14.32 ms per swap. Replay cost 21.93 ms. About 835 uploads per swap broke an actual pass. | [I-010](I-010.md). No change to Pulse, graphics options or fan policy. |
| 04:41 | Tested a helper for resetting one pool already returned by its fence. The command thread still waits for completion before using it. | [Single-pool lifecycle test](../_tools/test_submit_cost.py). |
| 04:44 to 04:46 | The reset helper made worker CPU time look better, but the game fell to 12.83 and 12.80 FPS from controls of 13.81 and 13.55. The CPU waiting for the helper was less busy while total CPU use rose slightly. Parked the change. | [Reset result](I-010.md#reset-result). The raw captures stay in .local. |
| 04:47 | Changed direction to replay. Two binds can become one when the vertex texture layout is empty between constants and pixel textures. Kept the original descriptor writes and every barrier. | [Binding experiment](I-010.md#independent-replay-experiment). No reduction in draw count intended. |
| 04:50 to 04:52 | The binding variant cut calls by 45%. Both its timings were inside the spread of the 13.44 and 13.65 FPS controls. Parked it too. | [Binding result](I-010.md#binding-result). Same stationary camera. |
| 04:53 to 04:57 | Switched to the SDK's cached Vulkan render passes without changing resolution or dropping draws. Guest and display rates both passed 21 FPS. Replay and pool reset together dropped by about 27 ms when comparing their individual medians. GPU busy rose to roughly 95%. | [I-010](I-010.md#measured-change). The first 30 s run lost two probe rows, so use the second, complete run for phase analysis. |
| 04:58 | Moved the choice to the launcher's existing Odin 3 16 GB Balanced tier. Advanced overrides still win. A separate cold launch wrote exactly one changed cvar. | [Device profile](../01-launcher/CONTEXT.md#balanced-on-odin-3). The process cap still comes from check30 for the test. |
| 05:00 to 05:03 | With the timers removed, the 30-capped game delivered 14.10 FPS, p95 100.20 ms. The GPU busy reading stayed at 99%. The next window lost the game layer and Android reported thermal status 2. Stopped the game. | [Uninstrumented check](I-010.md#uninstrumented-cross-check). A 22 on the overlay alone would have given the wrong impression. |
| 05:04 to 05:08 | After thermal status returned to 0, repeated the same launch. 18.81 FPS, p95 91.83 ms, CPU 32.65%, GPU busy 98.37%. Every clock sample read 1100 MHz. Bright regions still clip. | [Usage tool](../_tools/odin_usage.py) now supports optional clock and thermal readings. No increase to the fan policy or power target. |
| 05:08 to 05:09 | Reverted the temporary profile default. Both uninstrumented p95s were worse than 83.49 ms on dynamic passes. Keep checkpass30 for a process-only repeat with the same renderer choice. No setting changes needed. | Compare with check30. Next measure GPU time on retired submissions and split upload work. Investigate [white clipping](I-008.md) separately. |
| 05:10 | Installed the plain signed release. Original data, options, game root and settings hashes match. Verified installed APK hash, removed the disposable test data, cleared tracing and checked that both processes were gone. Thermal status 0. | Normal release uses the owner's existing preference. The 30 limit was for the tests only. |

## Pulse target comparison

At 05:24 to 05:33 UTC, the [matched 60 / 30 / 60 Pulse test](pulse-drivers.md) at a constant 30 game cap measured 13.97 / 13.72 / 13.96 presented FPS. No clear benefit. Leave Pulse at its original 60 target and revisit when the game approaches the cap. Plain build and original data verified, game stopped.

## GPU submissions and presentation

05:39 to 05:51 UTC. [I-011](I-011.md) measured 13.97 displayed FPS on dynamic passes and 17.29 then 15.94 on cached passes. Cached p95 was 100 ms at nearly 99% GPU busy. Keep the original default. In the repeat 710 guest advances produced 513 queue returns and 512 display intervals. Instrument UI paint requests, image acquisition and waits next. Check upload-related pass breaks in slots 2 and 3 separately. Original APK and data restored and verified, game stopped.

## Rendering before performance

The [integer lighting fix](I-008.md#integer-lighting-investigation-24-december) restored scene detail before bloom. The lighting test at 15 FPS with filtering override disabled was for image checks only. The new [gameplay panel](../01-launcher/CONTEXT.md#gameplay-performance-panel) shows the process cap and presentation rate separately. Keep recording and measurement conditions in the notes.

## Two-frame presentation check

06:28 to 06:35 UTC. [I-013](I-013.md) traced unconsumed guest outputs at the dock. Cached passes with two guest frames in flight delivered 313/313, versus 43 and 122 replacements at depth three. A fresh twopass30 build without paint tracing sustained 22.25 FPS, p95 66.77 ms, CPU 32.08%, GPU busy 98.35%. Keep it as an experimental control for render-pass work. Production and original data restored. The game is stopped.

## Short uploads and the new HUD

06:44 to 06:55 UTC. [I-014](I-014.md) measured 22.47 displayed FPS with graphs and 22.18 with timestamps. The 16-page experiment reached 19.30 from a different marker with one missing GPU record. Keep the two-frame cached path experimental and the 64-page default. Prioritize an isolated [driver test](pulse-drivers.md) and slot 2 dependency tracing. The system driver remains the only one measured.

## First driver comparison

07:01 to 07:10 UTC. [I-015](I-015.md) verified Gungnir 0.04 Alpha, Qualcomm system and Gungnir again in one diagnostic APK. Displayed FPS 29.00 / 22.38 / 28.72, p95 intervals 50.10 / 58.44 / 50.10 ms. Gungnir reduced GPU busy to 80-81% with game CPU near 33%. Prioritize slot 3, pacing and a moving route on the experimental path. Original data restored and plain system release installed. Game stopped.

## Managed drivers

07:18 UTC. [Managed Gungnir test](I-015.md#managed-driver-follow-up) delivered 28.13 FPS at 79.39% GPU and 33.00% CPU without GPU timestamp tracing, still on the experimental two-frame cached path. Continue with slot 3 and moving-route stability.

## Third submission timing

07:30 UTC. [I-016](I-016.md) found a median 73.98% of third-submission time in its final three segments. Trace compute categories, group counts and render target work there before pursuing general batching. Gungnir selected on this device.

[I-017](I-017.md) found a 0.041 ms median gap between the two segment 9 dispatch counts in the existing capture. Category probe built for the next available device run.

07:41 UTC. [I-017 results](I-017.md) found 48 dumps and 48 resolve copies in every sampled third submission. Time these operations in segment 9 next. Restored ordinary 30 FPS build.

07:51 UTC. [I-018](I-018.md) measured about 3.07 ms of dump and copy intervals. [I-019](I-019.md) rejected 8x8 groups. Profile the passes around the single segment 8 resolve and the expensive segment 9 draws next.

08:11 UTC. [Pass timings](I-020.md) and [bounded render areas](I-021.md) showed no convincing GPU improvement from the smaller area. [Texture analysis](I-022.md) identified nine accesses to one slot in a repeated draw.

08:32 UTC. [I-023](I-023.md) confirmed five optimized modules and no whole-frame gain. Return to measuring small upload interruptions by consumer.

[I-024](I-024.md) tested texture sign specialization offline. Profile the two busiest candidate masks before attempting device variants.
