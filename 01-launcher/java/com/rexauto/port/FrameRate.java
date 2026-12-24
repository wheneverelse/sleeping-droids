package com.rexauto.port;

import java.util.Locale;

final class FrameRate {
    // One-second samples can straddle a frame boundary. Only stabilize the label.
    static String label(double rate, int cap) {
        if (!Double.isFinite(rate) || rate < 0) return "N/A";
        long tenths = Math.round(rate * 10);
        if (cap > 0 && tenths >= cap * 10L - 1 && tenths <= cap * 10L + 9)
            return Integer.toString(cap);
        return String.format(Locale.US, "%.1f", rate);
    }
}
