# Harbour performance log for handover

**24 December 2026.** See [0.0.2 release verification](I-092.md). For development start with the [installed build](I-082.md) and [movement response results](I-091.md). The Odin has odinresponse with the fixed odinplay defaults.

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

[I-024 device results](I-024.md) found one all-zero sign pattern for each shader across the opening and dock. The HUD now rounds all live FPS values to whole numbers. Quick controls showed 17 and the HUD showed 20 and 30 in the opening. Use raw presentation intervals for comparisons.

09:03 UTC. [I-025](I-025.md) saved a median 0.350 ms in matched third submissions at 29.95 FPS in both windows. Thermal status 2 prevented the return control. Replicate in reverse order before shipping. [I-026](I-026.md) records the separate upload attribution question.

09:08 UTC. [Guarded shader replication](I-025.md#reverse-order-replication-0908-utc) saved 0.356 ms in the third submission across 144 matched triples. GPU use averaged 83.29% on the specialized path versus 84.71% generic. All windows held about 29.95 FPS at the dock. Check movement, first-use costs and normal render settings before promotion.

09:15 UTC. [Dynamic rendering and movement](I-027.md) reproduced the third submission gain at -0.415 ms. Four seconds of forward movement held 29.94 FPS. The mid-game switch created two pipelines in 35.175 ms combined. Test selection from first use with a matched generic route before promotion.

09:25 UTC. [Startup and movement](I-028.md) found one pipeline per shader at launch. Driver calls took 34.695 ms specialized versus 59.798 ms generic. Both display intervals were about 200 ms. Route FPS was mixed. [Investigate pacing](I-029.md) before attributing the remaining long intervals to shader cost.

09:31 UTC. [Pacing trial](I-029.md) found one long display interval without screenshots. The traced run had 54 with a lower GPU clock and slower buffer readiness. FrameTimeline lacked game SurfaceView tokens. Use untraced controls and clock-matched comparisons for [upload attribution](I-026.md).

09:47 UTC. [Upload sources](I-026.md) matched all 1,854 submissions. Index uploads triggered 75.3% of interruptions. Zero repeat vertex uploads ended a live pass. Measure how often an index upload is the only upload in the draw before trying the existing frame index pool. The diagnostic averaged 29.01 FPS with a lower minimum GPU clock than the control. No speedup claimed.

09:56 UTC. [Private index pool](I-030.md) reduced shared uploads but increased live pass interruptions. Stationary 29.94 FPS in all three windows. Median third submission change -0.128 ms across 241 draw-matched pairs. Leave the bypass disabled and deprioritize index-only changes. Keep the development APK installed between tests. Restore saves and preferences and stop the process immediately after capture.

10:06 UTC. [Combined experiment](I-031.md) preserved both switches and tested all four modes in reverse order as well. Slot 3 improved 0.466 ms together vs off. Relative to shaders alone the extra 0.098 ms reduction coincided with +0.100 ms in slot 2. Prefer shader-only controls and investigate segment 9 between passes. One missing serial excluded two GPU frames. Display held 29.94 FPS.

10:17 UTC. [Final dock capture](I-032.md) measured 4.235 ms in gaps in the last segment, 4.194 and 4.275 ms by half. Texture loads with image copies and EDRAM dumps with resolve copies account for 79% together. Next investigate the 2727-workgroup texture group. 29.94 FPS, no display gaps over 50 ms, game closed and data verified. Development APK retained with both flags off.

10:34 UTC. [Texture attribution](I-033.md) found new resolve generations for the first three textures in all 52 samples across two runs. Preserved forced 8-bit refresh while fixing dropped memory watch handles. Retest held 29.94 FPS with GPU 83.04% and game CPU 31.07%. Clock variation prevents a speedup claim. [Offline loader trial](I-034.md) reduced each of two loaders from eight conditional branches to one. Validate byte equivalence and benchmark behind independent flags before enabling. The installed development build contains neither experimental loader. Game closed and data verified.

10:43 UTC. [Loader comparison](I-034.md) passed all three synthetic byte checks, then held 29.94 FPS at 1100 MHz across nine Gungnir windows. Main submission changes vs generic were +0.074 ms for 64-bit, -0.004 for 32-bit and +0.059 for both. Keep loader bits off. Check direct storage-image feasibility for RGBA8 next. Thermal status ended at 1. Game stopped and data verified.

10:55 UTC. [Direct RGBA8 writes](I-035.md) removed two of four copies in the targeted interval. Summed GPU time fell 0.564 ms across 213 matched pairs at 29.94 FPS. Both trials beat adjacent controls. Keep the switch private pending an ordinary allocation baseline and moving-route checks. Next candidate is the RGBA16 reload.

11:03 UTC. [Combined direct writes](I-036.md) saved 0.779 ms across 222 matched pairs. Adding RGBA16 to RGBA8 saved 0.269 ms. Four image copies fell to one at the dock. Retain the private switch, check ordinary allocations on a moving route and investigate covering resolves before touching the small R8 video refresh.

11:14 UTC. [Lighting ownership](I-037.md) found two full lighting resolves per dock frame, with prior write access on all 1,752 sampled sources. Preserve guest writes and test combining each dump with its resolve.

11:26 UTC. [Fused lighting](I-038.md) matched the full synthetic guest buffer, saved 0.335 ms of summed GPU time across 209 stationary pairs, and held 29.94 FPS. The manual fusedplay build uses the saved launcher cap. Next check full-size RGBA8 fast resolves separately from depth.

11:36 UTC. [Manual 60 check and full-size RGBA8](I-039.md) measured 29.93 displayed FPS at a requested 60. Restored 30. The two-write test ran at 26.18 FPS with shifting clocks. No reliable gain.

11:44 UTC. [Sixteen RGBA8 writes](I-040.md) saved 0.471 ms across 210 matched pairs. All five windows held 29.93 to 29.94 FPS. Keep the shader optional for a moving route. Split the roughly 21 ms of command thread CPU outside replay and submit.

11:57 UTC. [Draw sampling](I-041.md) found about 7.2 ms in primitive preparation and 7.5 ms in final draw work. The dock held 29.93 FPS. [An isolated Odin CPU trial](I-042.md) suggests roughly 0.47 ms could be saved by avoiding temporary allocation for single memory ranges. Validate in-game before adoption.

12:10 UTC. [Single ranges](I-043.md) saved 0.309 ms median command CPU over 132 matched pairs. The repeat held 29.94 FPS. Keep the rangeplay default of 1. Vertex batching saved calls but increased bytes and did not improve command CPU. [Duplicate page reproduction](I-044.md) passed 20,002 host checks. Count duplicates on device before enabling any merge path.

12:21 UTC. [Page deduplication and two-range storage](I-044.md) removed about 1.4 MiB per dock frame of duplicate traffic introduced by batching. Against the mode 1 default, mode 4 saved 0.576 to 0.860 ms of command CPU and 0.239 to 0.301 ms of summed GPU time depending on matching order in the repeat. Issue interval sign changed. Keep mode 4 experimental pending a moving route and I-040 interaction test.

12:27 to 12:37 UTC. [Moving memory and RGBA8 trials](I-045.md) retained the 71% concentration in the third submission across complete captures and about 65% during movement. Combined mode saved 0.606 ms of GPU time on 44 second-leg pairs vs batching. No consistent display win. [Opening](I-046.md) sustained 20.50 to 21.09 FPS during a draw-heavy shot after a separate 2.9 s pause. Target the second issue interval and late graphics passes separately.

12:43 UTC. [Opening request timings](I-047.md) show 5.3 times as many single requests and 5.9 times as many upload batches during the skyline. Split alias lock and protection costs next. Late segments retained 65.36% of third submission GPU time.

12:51 to 12:55 UTC. [Physical mapping trial](I-048.md) shifted lock costs without improving matched frame intervals. Keep holdplay experimental. Segment 8 averaged 8.19 and 8.05 ms across the two captures.

12:59 UTC. [Segment 8 breakdown](I-049.md) classified all 744 sampled pairs. Guest pixel-only passes accounted for an estimated 3.18 ms. Investigate pass breaks around the repeated 2400-element draw and other guest passes.

13:04 to 13:10 UTC. [Render pass breaks](I-050.md) persisted under private indices. [Read-ahead](I-051.md) removed some passes but did not improve delivery. Keep both off.

13:13 to 13:26 UTC. [Residency audit](I-052.md) excluded almost all hits after the cooldown. [Bounded retries](I-053.md) reduced initial lock acquisition by 0.53 and 0.62 ms. Longer blocks did not reproduce a consistent frame gain at comparable clocks. Leave off. Return to texture load dependencies in segment 8.

13:30 to 13:44 UTC. [Texture dependencies](I-054.md) rule out blind reuse. [Direct depth conversion](I-055.md) saved a median 0.301 ms GPU at the dock with 29.94 FPS and 71.03% late share. Leave opt-in. The [producer audit](I-056.md) found eight eligible depth writes in every sampled dock frame. Test the 960x960 output first.

13:51 to 13:58 UTC. [Direct depth writes](I-056.md) saved 0.257 ms median GPU across matched dock frames and only 0.107 ms across whole blocks. Keep optional. [Opening thread waits](I-057.md) found an 8.486 ms median WAIT_REG_MEM off-CPU span. After subtracting it only 11/201 skyline issue intervals fit a 30 FPS period. All eight CPU cores were online in the measured skyline windows. Preserve guest synchronization.

14:03 to 14:13 UTC. [Neighbour audit](I-058.md) found 32.93% touching protections across separate calls. [Early notifications](I-059.md) saved 2.17 ms of median command CPU in 127 matched skyline pairs in the lower-overhead runs. Median issue interval fell 0.292 ms. Extra callbacks and no isolated display comparison yet. Leave opt-in and test constant settings on movement before promotion.

Overlay readability check on Odin 3. Installed the diagnostic launcher over the existing guardliteplay runtime with the experiment off. Verified graph collapse and restoration on the title screen, including retained samples. The shorter panel clears the floating Odin button. Frame delay keeps the existing handoffMs measurement. No performance comparison in this UI check. Original data and settings verified after stopping.

14:23 to 14:39 UTC. [Moving GPU trials](I-060.md) found a 0.560 ms median stationary colour gain across 35 equal-clock pairs. Combined GPU usage averaged 79.44% against 81.56% control, with insufficient matched movement. Same-generation texture gaps cost under 0.02 ms per qualifying frame in all three full windows. Follow [frequent passes](I-061.md) and verify attachment dependencies before merging.

14:45 UTC. [Live layer check](I-062.md) detected changed pixels for 31/31 first-layer broadcasts and 18/30 stale substitutions on one object. Reject unconditional reuse. Original texture uploads stayed enabled.

14:49 to 14:58 UTC. [GPU transition profiling](I-063.md) identified same-target uploads and their following draws across the two large submissions. [Targeted private indices](I-064.md) reduced uploads but added 69 passes and 0.240 ms GPU time at equal sampled clocks. Keep off. Check joint vertex and index dependencies before further changes.

15:03 UTC. [Vertex-ready private copies](I-065.md) retained 99.96% of current dock passes through the selected draw. Median reduction across 59 clock-matched pairs was 59 passes and 0.099 ms GPU. Submission two contributed the clearest gain. Keep experimental until repeated on movement.

15:09 UTC. [Four configurations in one session](I-066.md) gave a 0.612 ms median GPU saving for colour alone and 0.071 ms for selective index uploads alone at matched clocks. The second-submission lead did not repeat. Prioritize colour conversion and the remaining ninth segment.

15:19 UTC. [720p display texture](I-067.md) passed the synthetic comparison after correcting byte order. Median stationary GPU saving was 0.158 ms in 206 draw-matched pairs and 0.164 ms in 52 pairs rematched on draws and passes. Movement comparison insufficient. Keep experimental.

15:27 UTC. [Direct 720p write](I-068.md) matched all 3768320 synthetic bytes and removed one dump in every sampled trial. Mixed timing across 205 pairs, with no reliable full-frame benefit. Leave disabled.

15:35 UTC. [Combined depth paths](I-069.md) saved a median 0.621 ms over direct colour alone in 200 clock-matched dock pairs. Movement insufficient. Check late guest pixel passes and the separate cluster of long presentation intervals.

15:43 UTC. [Late shader ranking](I-070.md) measured 156 dock samples and 29 movement samples with direct depth and colour active. Keep pre-route samples separate from gameplay comparisons. See [updated test lengths](I-072.md). [The command CPU spike](I-071.md) did not repeat. Check common small passes and presentation timing during longer movement.

15:49 UTC. [Quick, half and full](I-072.md) measured 30 qualifying frames in 30 seconds and 28 in 96.5 seconds, all in the first 30. Use full for late pass merges. All 282 sampled d4e6 and bd21 transitions across two earlier dock traces had matching targets and upload-only gaps, allowing barriers. Check index and vertex dependencies before moving uploads.

15:56 UTC. [Late uploads](I-073.md) ruled out index-only work on three groups. Every b2d4 draw needed vertex and index uploads. The two other groups had 33259 vertex-upload draws and no shared index upload. Test overlap of recorded vertex copies with earlier pass reads next. Full route 29.94 FPS, 80.04% GPU, zero intervals above 50 ms, no speedup claimed.

16:03 UTC. [Vertex overlap](I-074.md) identified 43.84 possible one-pass moves per dock frame and 43.61 / 39.11 in motion. Diagnostic only. Check actual barriers and attachment operations for d4e6 before moving a copy. The half test covers many of these draws despite limited ninth-segment coverage.

16:10 UTC. [Adjacent command check](I-075.md) found 20.18 independent pairs per frame at the dock and 19.42 / 17.39 moving. The bd21 group usually follows vertex shader a405. Its second fetch uses a register index without per-read bounds enforcement. Keep the original render order until actual reads are bounded.

16:17 UTC. [Vertex bounds](I-076.md) found 7400 bd21 candidates following a405 with automatic indexing and consistent inputs. Restrict the experiment to the exact verified index formula.

16:22 UTC. [Guarded merge](I-077.md) removed 9.72 passes per trial dock frame. Only the strict 42 pairs showed a small GPU saving. Keep disabled. Investigate the second-leg GPU clock drop coinciding with 14 long intervals.

16:39 UTC. [Clock and core activity](I-078.md) found a similar fast-core idle event before merging existed. The control repeated the drop in draws without a stall, at 29.93 FPS and 80.20% GPU busy. Keep merges off and monitor placement alongside steady third-submission costs.

16:46 UTC. [Segment seven](I-079.md) found about 0.64 ms of mixed depth passes at the dock. A 30140-group resolve shift explains why segment seven alone is misleading. Track transfer rectangles across segment boundaries.

16:53 UTC. [Reverse paired depth](I-080.md) reproduced the depth gain at -0.589 ms median over 206 equal-clock dock pairs. Keep paired depth fixed for further tests.

16:57 UTC. [Vector stores](I-081.md) saved 0.925 ms at the dock on top of paired depth, with 107 of 133 equal-clock pairs faster. Eleven synthetic device checks passed. [Movement stalls](../04-issues/SD-001.md) remain open.

16:59 UTC. [Colour-only vector stores](I-081.md) improved 141 of 152 strict matches across two half-route windows. Prioritize a full colour-only dock comparison. No player defaults changed.

17:13 UTC. [CPU placement and dock colours](I-083.md) checked fixed odinplay. No gaps above 50 ms. All 193 dock-route mask samples allowed cores 0 to 7. Static surfaces tracked scalar references closely. The moving lamp needs a matched reference.

17:20 UTC. [Fixed play CPU cleanup](I-084.md) installed on Odin. 29.94 FPS with no intervals over 50 ms. Prioritize write notifications with constant settings. Native-size lamp comparison supersedes the downsampled red value.

17:35 UTC. [Four-page notifications](I-085.md) removed 705 calls per matched dock frame but showed no reliable frame-time benefit. Keep normal protections.

17:40 UTC. [Temporary CPU placement](I-086.md) delivered 29.94 FPS with zero gaps above 50 ms. Only one move inside the timed route. Keep disabled. Next split the opening second submission's 8 ms off CPU. For dock GPU load prioritize submission three at 19.18 of 26.72 ms.

21:33 UTC. [Five opening trials](I-087.md) isolated 5.11 ms of contended acquisition in submission two. Combined retries and shorter sleeps changed matched issue intervals by +0.040 ms. Leave both off. Profile the holder of the shared lock next.

21:53 UTC. [Lock ownership and permission trials](I-088.md) attributed 61% to 62% of contended elapsed to attempts that sampled page permission work. Smaller invalidations added callbacks and grouping calls saved little time. Keep fixed defaults and return to GPU timing for sustained load.

22:09 UTC. [Depth stores](I-089.md) added a measurable cutscene GPU saving over vector colour alone. [Changing write order](I-090.md) showed no consistent improvement. Retain the fixed vector pair. First-leg stalls clustered near GPU clock drops across both shader paths.

22:24 UTC. [Movement response](I-091.md) tested early release and an eight-close hold. The hold had one timed event and no long gaps. Immediate release failed to sustain fast placement twice during leg two. Leave both off until repeated against observation mode.
