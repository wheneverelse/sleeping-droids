# Does upload count explain submission time?

Offline reanalysis of the two stationary 64-page controls from [I-009](I-009.md). The priority remains splitting EndSubmission into measured spans. Upload count alone is a weak guide to the next optimisation.

## Reproduce

Run from the root with the private captures present.

```sh
python3 -B _tools/upload_split.py .local/cost-20261224-041923 .local/cost-20261224-042042
```

[The analyzer](../_tools/upload_split.py) restricts phase records to complete swap intervals inside one SurfaceFlinger window. It compares swaps with four EndSubmission calls, including any calls that did no work. Rest is submit minus replay minus queue within each swap. It includes driver and host work. All times are wall milliseconds. Medians of differences can differ from differences of medians.

| Run | Upload quartile | Median draws | Replay ms | Rest ms | Submit ms |
| --- | --- | ---: | ---: | ---: | ---: |
| First | Low | 4001 | 19.87 | 20.23 | 40.20 |
| First | High | 4000 | 23.49 | 19.58 | 43.32 |
| Repeat | Low | 3988 | 20.22 | 18.93 | 38.83 |
| Repeat | High | 3987 | 23.34 | 19.84 | 43.52 |

## Check for timing drift

Pair consecutive swaps without reuse. Require four calls each, at most ten draws difference and at least 200 uploads difference. Compare higher minus lower uploads within each pair. The thresholds are exploratory. Guest activity, frequency and GPU backlog can still differ.

| Run | Pairs | Replay longer | Median replay change | Median rest change | Median total submit change | Median swap interval change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First | 54 | 33 | +1.92 | -1.49 | -0.18 | +6.71 |
| Repeat | 47 | 26 | +1.20 | -1.55 | -0.01 | +4.23 |

The larger replay time in the quartiles weakens when comparing adjacent swaps. The total submission difference nearly disappears. Time can move between nested phases. A longer frame can also allow more guest writes. Count a win only when the whole workload improves. There is no demonstrated 3-4 ms saving here.

## Next decision

Split the remaining submission time into driver finalization, pool reset, flush and other host work. Compare thread CPU and wall times. Check whether active render passes actually end on upload. In the pinned SDK, VulkanSharedMemory::UploadRanges calls SubmitBarriers(true). The latter can end a pass even with no pending barriers. The dynamic attachment setup uses LOAD and STORE. Count actual restarts on the same target, including pass length and intervening dependencies. [Khronos tile rendering guidance](https://docs.vulkan.org/guide/latest/tile_based_rendering_best_practices.html) motivates checking bandwidth. It does not establish a spill on this device. Preserve required barriers and contents.

Keep the 64-page control. Accept a small repeatable improvement in complete swap time or power at matched throughput with no visual or pacing regression. If a change only shifts time between spans in two comparisons, park it. Track real presents, guest progression and the existing clipping defect. First stabilize 30 FPS, then evaluate 60 with fan operation, clocks, sustained power and utilization measured separately.
