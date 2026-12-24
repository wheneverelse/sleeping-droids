# Investigation queue

Use [issue records](../04-issues/CONTEXT.md) or the private analysis summary. Copy [the investigation template](../_templates/investigation.md), record a hypothesis and one controlled comparison. Update its status and link a reviewed result. Start with [the current queue](I-001.md).

For the separate 60 FPS investigation see [I-003](I-003.md) and [offline frame analysis](frames.md).

## Check

Check the same scene and build, isolate a single variable and report inconclusive results honestly. Avoid changing unrelated settings during launcher work.

See [I-004](I-004.md) for the GTA VI streaming comparison and paired 30 and 60 FPS tests.

[Odin Vulkan readback candidates](I-005.md) can be built individually. See [I-006](I-006.md) for timing builds and device status.

Read the [chronological handover](progress.md), [write-watch results](I-007.md), [image plan](I-008.md) and [30 FPS phases](I-009.md).

See [adjacent-swap checks](upload-split.md) before attributing replay time to uploads.

For the Vulkan pool reset and replay measurements see [I-010](I-010.md) and [the offline upload comparison](upload-split.md).

[Pulse and driver plan](pulse-drivers.md) includes disposable-run shutdown and device prerequisites.

For GPU time per submission, short passes and the gap between queue and screen counts see [I-011](I-011.md).

[Recording cost at the dock](I-012.md) compares recording on and off during one session.

[Presentation waits and guest frame depth](I-013.md) follows I-011 with the lighting fix enabled.

[Upload breaks by submission](I-014.md) compares slots with two guest frames in flight.

[Driver comparison](I-015.md) records the first verified Gungnir and system Vulkan trials.

[GPU intervals within a submission](I-016.md) follows the Gungnir comparison with a sampled pass breakdown.

[Compute dispatch categories](I-017.md) separates workgroup counts from elapsed time.

[Transfer timings](I-018.md) and [workgroup trial](I-019.md) follow the compute counts.

[Late render passes](I-020.md) and [guest render areas](I-021.md) follow the transfer experiments.

[Shader fetch analysis](I-022.md) ranks the next translation checks.

[SPIR-V trial](I-023.md) tests redundant loads in the expensive passes.

- [I-024 - Texture sign specialization](I-024.md)
