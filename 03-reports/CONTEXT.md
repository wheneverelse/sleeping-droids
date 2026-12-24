# Private performance reports

## Inputs and process

During play press Back, Save report, select scene and symptom, then confirm. Save report freezes up to 120 recent samples at the first tap. Reports retains the latest 20. Export reports writes a JSON array to a user-selected document. No upload service exists. Raw logs are separate and can contain private paths.

Version 1 includes time in epoch milliseconds, model, Android API, app version, disc, configured limit, scene, symptom and samples. Each sample contains elapsed ms, guest fps, process cpu percent normalized across available cores and device gpu busy percent when accessible. Null means unavailable. Labels are user-selected. The buffer can span scenes.

Keep inputs under .local. Run `python3 _tools/triage.py .local/harbour-reports.json > .local/candidates.md` from root. Pass additional exports or .log and .txt files to compare incidents and count log keywords. Identical exports deduplicate. Review the last ten samples and compare with [issue records](../04-issues/CONTEXT.md).

## Output and check

Copy [the report template](../_templates/report.md) into this folder. Include only reviewed observations, method and reproduction steps. Never infer a cause from counts. Confirm scene, device, sample duration and metric source before filing.

Current exports keep guest fps for compatibility and add presentFps (successful Vulkan presents per second), cap (effective startup FPS limit) and power (panel text). The report limit now uses the native startup value. Earlier reports may contain the saved preference instead. Zero means uncapped. External power labels do not measure energy use.

The optional handoffMs field is a mean per sampling interval. The [presenter patch](../02-recomp/handoff.patch) stamps a guest frame immediately before mailbox publication. A successful or suboptimal Vulkan queue present returns the end time. Only fresh frames claimed for that paint count. Missing samples are null. This excludes display scanout and does not measure input latency. Older reports lack this field.

## Public crash reports

Reports > Latest crash opens the last local summary. Copy and Save .txt work without GitHub. Open GitHub draft sends the displayed summary in a URL to GitHub and can leave it in browser history. The user can edit the issue and add reproduction steps before posting to [the public tracker](https://github.com/wheneverelse/sleeping-droids/issues). The summary is inline. If a separate attachment is useful, save the text file and select it in GitHub. Raw logs and performance exports are separate. The launcher cannot tell whether a draft was posted.

[Health samples](../01-launcher/java/com/rexauto/port/CrashSample.java) come from the game sampling thread even with the HUD hidden. The first reading is about a second after startup, then roughly every three seconds. Only the last four are retained in a private file, tagged with the launch time. Ignore mismatched launches and partial records. Native crash file timestamps may round down, so allow up to two seconds of clock skew. Very early crashes may have no sample.

The summary includes presented FPS, GPU busy percent, game CPU percent across cores, available system RAM in MiB, Android low-memory flag and threshold, core count, ABI, GPU and driver build, power, thermal status, temperatures, cap and handoff where available. RAM is Android available memory, including reclaimable memory. Device-wide values do not measure memory owned by the game. Elapsed time is relative to launch. Mission or location text is player-provided and stored only with the latest crash. No save parsing or automatic story progress detection.
