# Investigation queue

Use [issue records](../04-issues/CONTEXT.md) or the private analysis summary. Copy [the investigation template](../_templates/investigation.md), record a hypothesis and one controlled comparison. Update its status and link a reviewed result. Start with [the current queue](I-001.md).

For the separate 60 FPS investigation see [I-003](I-003.md) and [offline frame analysis](frames.md).

[Odin 3 optimization status](../knowledge/harbour-performance.md#odin-3-optimization-status) tracks which shader, eDRAM, submission and profiling proposals are in use, tested or still open.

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
- [I-025 - Guarded texture sign trial](I-025.md)
- [I-026 - Shared memory request origins](I-026.md)
- [I-027 - First use and movement under dynamic rendering](I-027.md)
- [I-028 - Startup shader selection and repeated movement](I-028.md)
- [I-029 - Presentation pacing](I-029.md)

See [I-047](I-047.md) for opening memory timings, [I-049](I-049.md) for segment 8, [I-050](I-050.md) for pass breaks and [I-051](I-051.md) for read-ahead. [I-052](I-052.md) and [I-053](I-053.md) cover residency and mutex trials.

[Segment 8 texture refreshes](I-054.md) led to the [direct depth loader](I-055.md). Compare clock-matched frames and complete blocks before changing defaults.

[Depth writes](I-056.md) cover the opposite side of the loader experiment. [Opening jitter](I-057.md) tracks thread waits and CPU scheduling by submission.

[Neighbouring protection calls](I-058.md) led to [early write notifications](I-059.md). Compare both 20-frame and lower-overhead 31-frame schedules.

[Moving dock comparison](I-060.md) tests three GPU paths together. [Pass ranking](I-061.md) identifies repeated work in the ninth segment.

[Layer comparison](I-062.md) measures how often two texture reuse shortcuts would change converted pixels.

[GPU transition costs](I-063.md) ranks pass and gap times across the second and third submissions.

[Targeted index buffers](I-064.md) tests the two frequent shader groups identified by I-063.

[Vertex readiness](I-065.md) restricts private index uploads to draws with synchronized vertex bindings.

[Combined colour and upload test](I-066.md) compares four configurations in one session.

[Direct display load](I-067.md) tests removing one staging copy from the final rendering interval.

[Display resolve](I-068.md) measures writing the 720p display image directly from the owning render target.

[Paired depth transfers](I-069.md) tests depth reads and writes together with colour resolves fixed.

[Pixel shader groups](I-070.md) ranks late passes on the combined depth and colour path.

[Dock stalls](I-071.md) separates command CPU spikes from GPU timing and watch setup.

[Short capture modes and late uploads](I-072.md) separates fast screening from dock validation.

[Late draw dependencies](I-073.md) checks whether private index copies could prevent the three recurring groups from breaking passes.

[Vertex upload overlap](I-074.md) checks page destinations against the preceding pass before any reordering.

[Adjacent pass commands](I-075.md) checks barriers, attachments and independent pairs for the vertex trial.

[Vertex fetch bounds](I-076.md) checks the index math and inputs of the most common preceding shader.

[Guarded pass merge](I-077.md) measures moving one independent transfer before a pair of draws.

[Clock drops during movement](I-078.md) aligns fast-core activity, GPU clocks and long presentation intervals.

[Segment seven costs](I-079.md) separates internal transfers, guest pixel groups and gaps in the third submission.

[Reverse depth comparison](I-080.md) checks paired depth paths in the opposite block order.

[Four-pixel stores](I-081.md) tests aligned vector writes for colour and depth resolves.

[Installed Odin development build and handover](I-082.md) records the fixed profile, checks and next experiments.

[CPU placement and dock colours](I-083.md) checks the installed Odin build against earlier runs.

[Fixed play timer removal and lamp check](I-084.md) ranks the next memory optimisation.

[Write notification trial](I-085.md) compares separate constant settings on the current profile.

[Command thread placement](I-086.md) investigates slow frames with the fast cores idle but available.

[Guest wait and lock trials](I-087.md) separate memory polling from the first shared-memory validity lock.

[Lock ownership and invalidation boundaries](I-088.md) tests smaller invalidations and grouping page permission changes.

[Incremental vector depth cost](I-089.md) and [consecutive guest writes](I-090.md) compare resolve shaders in the fixed profile.

[Command response trial](I-091.md) separates the first movement stall from isolated display hitches and checks temporary CPU placement.
