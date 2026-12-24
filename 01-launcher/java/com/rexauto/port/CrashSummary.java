package com.rexauto.port;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Only explicitly recognized fields may leave the raw native crash log. */
final class CrashSummary {
    static final String TRACKER = "https://github.com/wheneverelse/sleeping-droids/issues";
    private static final Pattern SIGNAL = Pattern.compile(
        "(?m)^signal: (SIGSEGV|SIGBUS|SIGILL|SIGFPE|SIGABRT|SIGTRAP)\\b");
    private static final Pattern FRAME = Pattern.compile(
        "(?m)^(pc:|  #[0-9]{2}) 0x[0-9a-fA-F]+  " +
        "(lib(?:main|rexruntime|rexgpu-xenos|c|vulkan|vulkan_freedreno|SDL[23])\\.so\\+0x[0-9a-fA-F]{1,16})\\b");

    static String describe(String raw, String reason, String model, int sdk, String version, String launch) {
        Matcher signal = SIGNAL.matcher(raw);
        String kind = signal.find() ? signal.group(1) : reason;
        String safe = model.replaceAll("[^a-zA-Z0-9 ._()-]", "").trim();
        StringBuilder out = new StringBuilder(kind).append("\nAndroid API ").append(sdk)
            .append(" / ").append(safe, 0, Math.min(48, safe.length()))
            .append("\nSleeping Droids ").append(version).append("\n").append(launch);
        Matcher frame = FRAME.matcher(raw);
        for (int i=0; i<10 && frame.find(); ++i)
            out.append("\n").append(frame.group(1).trim()).append(" ").append(frame.group(2));
        return out.toString();
    }

    static String draft(String report) {
        return "### What happened just before the crash?\n\n"
            + "Please add the scene and steps here. Leave out personal information.\n\n"
            + "### Crash summary\n\n~~~text\n" + report + "\n~~~";
    }
}
