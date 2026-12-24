# Android launcher and quick controls

## Inputs

Use [SetupActivity](java/com/rexauto/port/SetupActivity.java), [MainActivity](java/com/rexauto/port/MainActivity.java), [Harbour](java/com/rexauto/port/Harbour.java), [GraphicsSettings](java/com/rexauto/port/GraphicsSettings.java) and [Session](java/com/rexauto/port/Session.java). The local host supplies the Gradle project, SDL and inherited resources. Staging copies this folder over it.

## Process and outputs

The launcher verifies the SHA-256 of default.xex and checks presence of 18 nonempty archive and index files and the data directory. It never claims a complete ISO hash. Display controls the next game launch. Frame limit, preset, resolution, filter, video mode, V-Sync, aspect ratio, orientation, tolerant mode and overrides are startup-only. Brightness and the stats overlay are session controls. Back opens the menu without guaranteeing a pause. Confirmed exit closes the isolated game process.

## Check

Build with [the launcher script](../_tools/launcher.sh). Inspect empty setup in an isolated package, verify a known build, tap the full badge, exercise L1, R1, A and B, open Display, and confirm Back opens the menu and return closes only the game. Follow [the settings checklist](../knowledge/settings.md) for changes.

## Runtime options

Display opens [the multiline editor](java/com/rexauto/port/RuntimeOptionsActivity.java). Save options commits the whole validated draft. Blank lines and comments starting with # are ignored. Return or Add line creates another entry. Avoid secrets because the host writes settings to device storage. Custom entries override the preset and Display values on the next launch.

During play, Back opens Quick controls. Runtime options compares requested entries against [the native startup values](../02-recomp/startup-values.patch). Overrides appear first. A green check means identical text. Unknowns and differences stay visible. The panel is read-only and does not prove a renderer path executed. See [device checks](../05-investigations/runtime-options.md).

## Balanced on Odin 3

Keep the existing dynamic Vulkan rendering default. [The cached-pass experiment](../05-investigations/I-010.md#uninstrumented-cross-check) reduced CPU time but increased GPU load and slow-frame times. The 16 GB tier still selects the original texture budget. Explicit runtime options override the preset at launch. No new setting or preference migration.

## Gameplay performance panel

[FramePanel](java/com/rexauto/port/FramePanel.java) starts visible with BuildConfig.DEBUG or a HARBOUR_BENCH build. Ordinary releases start hidden regardless of signing key. The staging script generates HarbourBuild before compilation. Back opens Quick controls, where Show stats and Hide stats apply for the current session. The panel steps aside while Quick controls is open. The launcher Display preference sets the next launch cap. A diagnostic process can override it.

FPS counts successful or suboptimal Vulkan queue presents per second. It approximates display delivery and can include repeats. Use SurfaceFlinger for controlled tests. CAP comes from native startup values. CPU is game process time normalized over all cores. GPU is device busy time when readable. PWR shows AC, USB or EXT on external power. Only battery discharge with valid current and voltage gets an estimated whole-device wattage. Missing readings show N/A.

Enabling stats opens both panels. Tap either panel to collapse. Tap the compact panel to restore the last 30 seconds in the opposite corner. Back and Resume retain the chosen layout. GPU comes before CPU to match Pulse. Both use a fixed 0 to 100% scale. Frame delay measures the mean interval from publishing a guest frame to a successful or suboptimal Vulkan present return. It excludes scanout and input latency. Keep the report key `handoffMs` for compatibility. The graph uses milliseconds with a scale that doubles from 50 ms to fit the visible samples. The graph samples once a second even when collapsed. Missing data breaks the trace. Neither view takes controller focus.

Both panels adjust for visible status bar insets when SDL regains focus. The [driver test](../05-investigations/I-015.md) reproduced the clipping and verified the release fix.

## Graphics drivers

The Drivers tab uses [GpuDriver](java/com/rexauto/port/GpuDriver.java) to install a local ARM64 driver ZIP into private storage. Import never selects a pack. Selection is immediate and atomic for the next launch. The system entry clears the config. Removing the selected pack also clears the config. Removing a stored copy leaves the original ZIP alone. The picker only accepts local user choices through Android's document provider. Native code in a pack runs in the app process, so only use trusted sources. Format checks do not certify safety.

[DeviceStats](java/com/rexauto/port/DeviceStats.java) reads the successful Vulkan device's [native identity](../02-recomp/driver-readout.patch). The Drivers tab distinguishes next launch from the last successful Vulkan initialization. Quick controls shows the active driver read-only in Runtime options. The expanded HUD shows the model, RAM, active driver and guidance. The 16 GB Odin 3 Portal tier accounts for reserved memory. Other devices use advertised memory when distinct, otherwise usable GiB. While stats are enabled the existing worker reads named CPU and GPU thermal zones once per sample. Each shows its hottest readable sensor in Celsius. Missing readings show N/A. No battery-temperature substitute.

System is the initial compatibility option. A chosen driver persists until changed or removed. The known Gungnir binary earns the FPS recommendation only on the tested model. Other packs are unrated. See [the dock trials](../05-investigations/I-015.md). Always check for a fallback. No driver switches during play.

The expanded HUD shows device-wide used memory (Android total minus available) against model capacity. On the 16 GB Portal this avoids treating reserved memory as occupied app memory. The small driver name stays visible. Its FPS recommendation fades over 400 ms after five seconds of display and returns when the graphs reopen. A fallback remains visible.

Display defaults to 30 FPS when no preference exists. Manual limits persist across launches. Quick controls reads the startup cap. Guest vblank stays at 60 Hz.

## Crash recovery

[CrashInbox](java/com/rexauto/port/CrashInbox.java) captures the selected driver, scale and cap before starting the game. These are preferences, so fallback drivers and runtime overrides can differ. On launcher resume it consumes a new native crash file or checks Android 11+ exit history for a crash, ANR or low-memory kill in the game process since launch. Normal exits and user stops alone do not trigger a prompt. Unsupported devices and missing exit records can leave a crash undetected.

[CrashSummary](java/com/rexauto/port/CrashSummary.java) builds a short report from allowed fields. Keep diagnostics private by default. Never include full addresses, paths, game files, arbitrary driver names, launch overrides or raw logs in a GitHub URL. The latest summary survives dismissal and is replaced on the next crash. Review the [report workflow](../03-reports/CONTEXT.md). Test with a synthetic crash in an isolated application ID. Confirm one prompt, dismissal, restart, Reports retrieval and file export. Never post a test issue.

[FrameRate](java/com/rexauto/port/FrameRate.java) stabilizes the live label at the selected cap from 0.1 below to 0.9 above, measured in displayed tenths. Other live values round to the nearest whole FPS, including uncapped mode. Raw timing samples retain their precision.
