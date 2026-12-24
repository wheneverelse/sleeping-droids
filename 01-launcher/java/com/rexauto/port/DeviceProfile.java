package com.rexauto.port;

import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;
import java.util.Locale;
import java.util.Map;

final class DeviceProfile {
    private final int softMiB;
    private final int hardMiB;
    private final boolean odin3;

    DeviceProfile(String model, long ramMiB) {
        String name = model.toLowerCase(Locale.ROOT).replace(" ", "").replace("_", "");
        odin3 = name.startsWith("odin3");
        boolean odin2 = name.startsWith("odin2");
        // Android reports usable memory after hardware reservations.
        if (odin3 && ramMiB >= 13312) {
            softMiB = 768;
            hardMiB = 1152;
        } else if ((odin3 || odin2) && ramMiB >= 10240) {
            softMiB = 512;
            hardMiB = 768;
        } else if ((odin3 || odin2) && ramMiB >= 6656) {
            softMiB = 320;
            hardMiB = 512;
        } else {
            softMiB = 192;
            hardMiB = 384;
        }
    }

    static DeviceProfile read(Context context) {
        ActivityManager.MemoryInfo info = new ActivityManager.MemoryInfo();
        context.getSystemService(ActivityManager.class).getMemoryInfo(info);
        return new DeviceProfile(Build.MODEL, info.totalMem >> 20);
    }

    void apply(Map<String, String> options) {
        options.put("texture_cache_memory_limit_soft", Integer.toString(softMiB));
        options.put("texture_cache_memory_limit_hard", Integer.toString(hardMiB));
        options.put("anisotropic_override", odin3 ? "3" : "0");
        // Preserve CPU-visible GPU results used for lighting and effects.
        options.put("readback_memexport", "true");
        options.put("vulkan_readback_memexport", "true");
        options.put("async_shader_compilation", "false");
        // The first splash logged 148 floating-point stub warnings in 156 lines.
        options.put("log_level", "error");
        options.put("env.REX_PROFILE", "0");
        // Chase visibility depends on actual query results.
        options.put("occlusion_query_enable", "true");
        options.put("vulkan_allow_present_mode_fifo_relaxed", "false");
    }
}
