# Native runtime and code generation

## Inputs and process

[Build](../build.sh) checks the private retail XEX under .local/game, runs ReXGlue 0.10.0 with [the manifest](harbour_manifest.toml) and [function boundaries](retail.toml), and integrates [native hooks](src/main.cpp) into the Android host. The [native host patch](native.patch) and [SDK patch](pacing.patch) apply to separate repositories. The latter also exposes the guest frame counter via JNI. Edit source patches here. Local clones are build inputs and caches.

## Output and check

The staged APK must start the supported disc 76B40B17 version 0.0.0.10. Compare the same scene on the same device before making a performance claim. Keep generated code private. [Prior observations](../03-reports/R-001.md) distinguish guest and presented frames.

[Startup values](startup-values.patch) applies after native.patch. Only settings keys read by the native host are eligible. After OnInitialize succeeds, the game thread captures registered cvars and requested environment entries, then publishes an immutable map for JNI. Rebuild native code after editing the patch. Later changes are outside this startup comparison.

## Timing builds

[Frame cost](frame-cost.patch) instruments the generic and Vulkan command processors. The build stages [the shared timing header](src/harbour_cost.h) into the local SDK. [I-006](../05-investigations/I-006.md) defines the optional baseline, readback and query builds and their interpretation. A normal build removes both candidates.

[Write watch](write-watch.patch) preserves callbacks for exact physical aliases. [Android event wait](android-event-wait.patch) disables poll sentinels in the SDL blocking loop. [I-007](../05-investigations/I-007.md) lists the normal and diagnostic variants. [I-009](../05-investigations/I-009.md) describes the 30-only phase comparison. Only use diagnostic APKs for isolated tests. Follow with a plain build.

[Mapping lookup](maps-lookup.patch) checks the requested VMA first on a protection cache miss. Apply to the Android performance patch before the optional I-009 lookup switch. Plain builds retain this optimization and strip the diagnostic switch, phase probes, page-width experiment and in-process 30 override. See [the timings](../05-investigations/I-009.md).

[Submission diagnostics](../05-investigations/I-010.md) use submit30 for a breakdown, reset30 for the retired-pool helper, bind30 for paired binds or pass30 for the cached render-pass startup experiment. The helper and combined binds were rejected. A plain build removes the diagnostic patches. Use checkpass30 for the same cached path without submission profiling, paired with check30. The original Balanced default remains in place.

[GPU timing and presentation](../05-investigations/I-011.md) uses gpu30 for dynamic rendering and gpupass30 for cached passes. Both are temporary 30 FPS diagnostics. Rebuild normally to remove GPU queries and queue logging.

[Lighting](../05-investigations/I-008.md) uses [SPIR-V exponent selection](texture-exponent.patch) and the [integer light buffer conversion](integer-lighting.patch). [Present counter](present-counter.patch) adds a separate count of successful or suboptimal queue presents for the gameplay panel. Preserve guestFrames for historic report comparisons. Remove the counter patch before reversing the optional I-011 instrumentation, then reapply it last.

[Presentation experiment](../05-investigations/I-013.md) uses paint30 or paintpass30 builds. These only add instrumentation and an optional earlier guest fence wait. The stock three-slot resource ring remains intact. Apply the paint probe after the present counter and reverse it first.

[Handoff timing](handoff.patch) uses the [mailbox stamps](src/harbour_handoff.h) in both presenter translation units. Apply last and reverse first. No additional GPU waits or per-frame JNI calls. See [sample semantics](../03-reports/CONTEXT.md).

[Driver lab](../05-investigations/I-015.md) uses driverpass30 for a private two-driver APK. A normal build removes the diagnostic patches and checks for stray payloads.

The regular build now includes the pinned loader and its notices, with no bundled Vulkan replacement. [Driver inputs](../_tools/driver_inputs.sh) only extract the Gungnir payload for the private lab. The [managed APK check](../_tools/driver_check.py) expects the loader but rejects a bundled freedreno binary. Run a full native build before using launcher-only builds from an older checkout. The host reads gpu_driver/driver.txt before Vulkan initialization. [Driver readout](driver-readout.patch) publishes identity after successful device creation. The lab variant keeps its separate marker selection.
