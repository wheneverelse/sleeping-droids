# Native runtime and code generation

## Public build

Use `HARBOUR_BENCH=publicplay bash build.sh` to test the release renderer locally. This applies the [fixed profile](../05-investigations/I-082-fixed.patch) and [gates it by Vulkan device and driver](public-play.patch). Only Turnip version 0x06863063 on Adreno 830 qualifies. Other drivers use the standard paths. GPU timing queries are removed. The route injector is skipped. Plain `bash build.sh` remains the baseline. See [release checks](../05-investigations/I-092.md).

## Inputs and process

[Build](../build.sh) checks the private retail XEX under .local/game, runs ReXGlue 0.10.0 with [the manifest](harbour_manifest.toml) and [function boundaries](retail.toml), and integrates [native hooks](src/main.cpp) into the Android host. The [native host patch](native.patch) and [SDK patch](pacing.patch) apply to separate repositories. The latter also exposes the guest frame counter via JNI. Edit source patches here. Local clones are build inputs and caches.

The [streaming refresh patch](texture-watch.patch) preserves live memory watches during forced 8-bit texture reloads. See [texture attribution and validation](../05-investigations/I-033.md). The optional texture30 probe is separate from the correction.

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

For the current private 30 FPS memory comparison see [I-043](../05-investigations/I-043.md). Build with `HARBOUR_BENCH=rangeplay bash build.sh`. Single ranges are optimised by default in this build. Same-draw vertex batching is a separate diagnostic switch. A regular build reverses both paths.

[Page deduplication](../05-investigations/I-044.md) uses `HARBOUR_BENCH=pageplay bash build.sh`. This adds modes 3 and 4 to the rangeplay comparison while retaining mode 1 by default.

[Segment 8 pass breaks](../05-investigations/I-050.md) use the breaksplay build. Three separate opt-in diagnostics extend it. [aheadplay](../05-investigations/I-051.md) tests bounded vertex reads, [residentplay](../05-investigations/I-052.md) checks CPU page validity, and [retryplay](../05-investigations/I-053.md) measures bounded mutex retries. Clear the associated debug properties after each run. None changes launcher preferences.

[loads8play](../05-investigations/I-054.md) tracks refresh causes. [depth8play](../05-investigations/I-055.md) adds an experimental direct depth conversion. Use the diagnostic APK only for comparisons because allocation flags may differ even with the property cleared.

[zwriteplay](../05-investigations/I-056.md) tests direct D24S8 writes. [waitplay](../05-investigations/I-057.md) adds per-submission command thread wait counters and a scheduler sample. Clear both depth properties for baseline timing.

[neighboursplay](../05-investigations/I-058.md) measures adjacent protections. [guardplay](../05-investigations/I-059.md) can start write notifications early within one guest page. The latter is disabled by default.

[nineplay](../05-investigations/I-060.md) samples the ninth segment including the gap after the last render pass. Colour and depth experiments remain opt-in.

[texcheckplay](../05-investigations/I-062.md) compares six-layer texture data on the staging path without changing the uploaded image.

[edgesplay](../05-investigations/I-063.md) measures GPU time before and during passes in both large submissions.

[hotindexplay](../05-investigations/I-064.md) restricts the private index experiment to two frequent pixel shader groups.

[readyindexplay](../05-investigations/I-065.md) checks whether an open pass survives a draw using private indices and existing vertex bindings.

[displayplay](../05-investigations/I-067.md) adds a guarded 1280x720 endian-zero image loader to the diagnostic runtime.

[screenplay](../05-investigations/I-068.md) holds the direct display load fixed and alternates its producer.
