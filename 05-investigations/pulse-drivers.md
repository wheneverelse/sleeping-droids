# Pulse 30 and driver comparison

24 December 2026. Pulse comparison completed and original target restored. No third-party driver installed. [I-010](I-010.md) left the plain release installed and both Harbour processes stopped. The repeat cached-pass run was 18.81 FPS, p95 91.83 ms and 98.37% sampled GPU busy. Its two halves fell from 20.39 to 17.47 FPS despite a sampled 1100 MHz clock. Check drift in every comparison.

## Matched dock results

Odin 3 Portal, AutoTDP Balanced 12.5 W, system driver, dynamic passes, game process verified at 30 FPS via HarbourProbe. Same archived check-map.apk in each launch (SHA-256 a824cb4ed8f56892f01bd553e1aabfd0a06951b1d233b66e81b5093f9c6a6302). Restored identical app data between runs. Confirmed the stationary 40 m dock with two image comparisons before each 32 s timed window. No video capture. Rates below use actual SurfaceFlinger presentations.

| UTC | Pulse target | FPS | First / last half FPS | p95 ms | Worst ms | Mean CPU % | Mean GPU busy % | Median GPU MHz |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 05:24:11 | 60 | 13.97 | 13.97 / 13.97 | 83.52 | 108.56 | 28.52 | 74.65 | 900 |
| 05:28:10 | 30 | 13.72 | 13.65 / 13.78 | 100.19 | 125.20 | 28.42 | 73.74 | 900 |
| 05:32:08 | 60 | 13.96 | 13.93 / 14.00 | 83.51 | 108.55 | 28.23 | 82.42 | 832 |

Keep the original Pulse target. There is no demonstrated gain from lowering it here. Only one 30-target measurement, so the p95 regression needs replication before attributing it to Pulse. The slower GPU clock on the repeat control complicates utilization comparisons. Thermal status remained 0. No reliable watts or fan speed. The right-hand crop remained over 94% near-white. These runs cannot establish unique guest progression or moving-route smoothness. Revisit AutoTDP once gameplay can approach 30 FPS. Prioritize GPU timestamp attribution and upload costs from [I-010](I-010.md).

Private summaries under .local/bench use pulse-map60a, pulse-map30 and pulse-map60b. Exclude pulse-a60 at 05:20:06 (6.12 FPS). The stale check30.apk archive predates the faster lookup. Verify actual binary identity independently of build-mode names. The finish helper cleared the game PID after each window. Confirmed Pulse back at 60 and Balanced 12.5 W, original installed APK hash, all six data and configuration hashes, no residual benchmark copies, and both Harbour processes stopped. Wireless ADB used alternate local server port 5041.

## Paired test procedure

1. Use authorized disposable benchmark state at the same warm 40 m dock. Keep the system driver, 64 pages, dynamic passes, game process cap 30 via check30, recording off, Balanced 12.5 W and original fan policy. Verify process cap from HarbourProbe. Keep checkpass30 separate as a later GPU stress case.
2. Photograph or note original Pulse settings privately before changes. Confirm Pulse AutoTDP's actual target independently of the launcher. Compare Pulse 60, 30, then restored 60 with otherwise identical conditions. These are controller targets while Harbour stays capped at 30 throughout. Start each run at comparable temperature and thermal status 0. Avoid switching surfaces during the run. Reject black frames, changed workloads and surface loss.
3. At the marker run the following once per disposable session. It force-stops the matching Harbour package, losing unsaved progress. Never run this on a user's play session.

```sh
python3 -B _tools/finish_bench.py --seconds 32 --stop-after
```

The [helper](../_tools/finish_bench.py) runs display and usage sampling together, aborts at thermal status 2 or missing thermal data, checks the game PID before stopping, then verifies it disappeared. It cannot stop a disconnected device or survive host termination by SIGKILL. If shutdown is unconfirmed, check immediately and close the test manually. Restore the original Pulse target, game data and plain build even on failure. Do not equate thermal status with fan speed.

4. Compare both halves, p95, >50 ms gaps, actual presents, guest progress, CPU, GPU, clocks and, where available, power and fan RPM. Neither Pulse target guarantees control below 30 FPS. Seek lower power at comparable pacing. Repeat only if the effect exceeds baseline drift.

## Driver candidates

Update at 07:02 UTC. See [I-015](I-015.md) for the later diagnostic APK, measured Vulkan identities and driver results. The remainder of this section describes the earlier state.

The current release APK includes libc++_shared, libmain, librexgpu-xenos and librexruntime. Its CMake input lacks libadrenotools and the build copies no driver hooks. A picker implementation exists but there is no visible entry. No runtime override can fix missing native loader support. Keep the system driver as control. A separate experimental APK needs a pinned loader, packaged hooks, device-local storage, verified active Vulkan driver identity and reliable fallback. Reject silent system-driver fallback as a comparison. Never replace the device-wide driver.

1. [StevenMXZ Gen8 V41](https://github.com/StevenMXZ/Adreno-Tools-Drivers/releases/tag/v27-r4), 13 December. Use the plain Gen8 ZIP as an upstream Mesa comparison. Confirm A830 and Android compatibility before testing.
2. [Gungnir 0.04 Alpha](https://github.com/portaps/Gungnir/releases/tag/v0.04-Alpha), 20 December. Most interesting targeted experiment. [0.03 notes](https://github.com/portaps/Gungnir/releases/tag/v0.03-Alpha) discuss Odin 3 and routing certain render passes to system memory. [December coverage](https://overclockedhq.com/news/gungnir-turnip-adreno-830-alpha) focuses on emulation workloads. Harbour recorded about 835 upload-induced pass ends in a swap, yet no meaningful query work in the dock controls. Count the distribution of draws per pass first. A 32-draw heuristic may rarely trigger. Do not disable synchronization for speed.
3. [Banners Turnip 20261224 A8xx](https://github.com/The412Banner/Banners-Turnip/releases/tag/v27.0.0-20261224), 24 December. Experimental CI build, no device validation in its release notes. Reserve for a specific fix or regression check. Select the AdrenoTools A8xx package only.

[Odin community reports](https://www.reddit.com/r/OdinHandheld/comments/1t27ysq/turnipqualcomm_drivers_for_the_odin_3/) vary by application. No verified Harbour speedup. Test each driver separately after the Pulse comparison. Compare cold compile, warm repeats, visible lighting, material correctness, surface recovery and crash behavior. Stop on hangs or thermal rise.

## Work split

Medium can handle matched captures, offline timing analysis, loader packaging checks, driver release review and regressions. Reserve High for synchronization and data dependency changes, native driver integration review and final acceptance. The next low-cost renderer measurement is a draw-count histogram per active render pass, with cause and same-target restart counts. Never infer physical tile traffic solely from pass counts.

## APK packaging check, 24 December

Historical preflight before I-015. The new driverpass30 build checks the pinned driver payload as well as these markers.

Run `python3 -B _tools/driver_check.py path/to/app-release.apk --require-loader` on any proposed custom build. The [offline check](../_tools/driver_check.py) looks for five ARM64 libraries and the entry and handle markers. It never loads a driver. The release examined after [I-014](I-014.md) had the handle reader in librexruntime, but libmain lacked the publisher and loader call. The APK lacked all five libraries.

The host CMake default searches next to the SDK for libadrenotools. Explicitly isolate that path and the staging directory for a pinned experimental build. Otherwise a cached CMake variable or leftover hook files could change the control. The current [build script](../build.sh) only stages the four system-build libraries. Verify fallback with the same package and no driver selected, then confirm the live Vulkan driver name and version for each test. A picker label or a passing file check cannot distinguish silent fallback. Keep the system default until the driver wins with correct lighting and stable resume.

## Overlay comparison on Pulse 2.0.4

The installed Pulse version uses [CPU clock weighting](https://github.com/keiretrogaming/pulse/blob/v2.0.4/app/src/main/java/com/kei/pulse/data/SystemTuning.kt#L534-L557) for busy time across system cores. Harbour reports the game's process CPU time divided by wall time and core count. They answer different questions. [GPU load](https://github.com/keiretrogaming/pulse/blob/v2.0.4/app/src/main/java/com/kei/pulse/data/SystemTuning.kt#L672-L682) is KGSL busy percent times current MHz divided by selectable maximum MHz when available. Harbour displays the raw KGSL value. Different polling times can add noise.

Use `python3 -B _tools/odin_usage.py --replay .local/usage-20261224-080815.txt --max-mhz 1100` for the Portal. Live conditions sampling uses the highest available frequency as the reference. This approximates Pulse if its selectable maximum matches. The [dock trial](I-021.md) showed close agreement at full clock. No simultaneous cutscene clock capture. Neither reading measures watts.
