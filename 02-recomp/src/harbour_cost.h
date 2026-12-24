#pragma once

#include <android/log.h>
#include <sys/system_properties.h>
#include <time.h>
#ifdef HARBOUR_SUBMIT
#include "harbour_submit.h"
#endif

// The build prepends HARBOUR_BENCH to the copy of this header in the SDK.
// Both command processors are part of librexgpu-xenos and share the TLS below.
namespace harbour {
// The Odin firmware discards WARN, even for an explicitly enabled log tag.
// Only diagnostic APKs use ERROR transport for these tagged measurements.
inline constexpr int priority = HARBOUR_BENCH[0] ? ANDROID_LOG_ERROR : ANDROID_LOG_WARN;
inline long long now(clockid_t clock = CLOCK_MONOTONIC) {
  timespec t{};
  if (clock_gettime(clock, &t)) return 0;
  return t.tv_sec * 1000000000LL + t.tv_nsec;
}

inline bool tracing() {
  char value[PROP_VALUE_MAX] = {};
  bool requested = __system_property_get("debug.harbour.trace", value) == 1 && value[0] == '1';
  return HARBOUR_BENCH[0] != '\0' || requested;
}

struct Cost {
  int calls = 0;
  long long ns = 0;
};
struct Frame {
  Cost draw, copy, query, full, fence, pipeline, texture, swap;
  Cost ring, reg, fast, invalidate;
  Cost prim, rt, bind, ranges, lock, upload, opening, submit, replay, queue;
  unsigned long long bytes = 0, fast_bytes = 0, invalidate_bytes = 0;
  unsigned misses = 0;
};
#ifdef HARBOUR_PUBLIC
inline constexpr bool enabled = false;
#else
inline thread_local const bool enabled = tracing();
#endif
inline thread_local Frame frame;

struct Timer {
  Cost& cost;
  long long start;
  explicit Timer(Cost& c) : cost(c), start(enabled ? now() : 0) {}
  ~Timer() {
    if (start) {
      cost.ns += now() - start;
      ++cost.calls;
    }
  }
};

inline void startup() {
  __android_log_print(priority, "HarbourProbe", "worker trace=%d build=%s",
                      int(enabled), HARBOUR_BENCH[0] ? HARBOUR_BENCH : "normal");
}

inline void finish() {
  if (!enabled) return;
  static thread_local long long last = 0, last_cpu = 0;
  static thread_local unsigned long long sequence = 0;
  auto end = now();
  auto cpu = now(CLOCK_THREAD_CPUTIME_ID);
  auto& f = frame;
  if constexpr (__builtin_strcmp(HARBOUR_BENCH, "paired") == 0) {
    static thread_local int previous = -1;
    char mode[PROP_VALUE_MAX] = {};
    int legacy = __system_property_get("debug.harbour.trace", mode) == 1 && mode[0] == '1';
    if (previous != legacy) {
      __android_log_print(priority, "HarbourProbe", "end=%lld legacy=%d", end, legacy);
      previous = legacy;
    }
  }
  if (last) {
    __android_log_print(priority, "HarbourCost",
        "end=%lld dt=%lld draws=%d draw=%lld copies=%d copy=%lld queries=%d query=%lld "
        "fulls=%d full=%lld bytes=%llu fences=%d fence=%lld pipe=%lld tex=%lld swap=%lld "
        "seq=%llu cpu=%lld rings=%d ring=%lld regs=%d reg=%lld fasts=%d fast=%lld "
        "fastbytes=%llu misses=%u invs=%d inv=%lld invbytes=%llu "
        "prim=%lld rt=%lld bind=%lld ranges=%lld lock=%lld upload=%lld opening=%lld "
        "submit=%lld replay=%lld queue=%lld submits=%d uploads=%d requests=%d phases=%d",
        end, (end-last)/1000, f.draw.calls, f.draw.ns/1000, f.copy.calls, f.copy.ns/1000,
        f.query.calls, f.query.ns/1000, f.full.calls, f.full.ns/1000, f.bytes,
        f.fence.calls, f.fence.ns/1000, f.pipeline.ns/1000, f.texture.ns/1000, f.swap.ns/1000,
        ++sequence, (cpu && last_cpu) ? (cpu-last_cpu)/1000 : -1,
        f.ring.calls, f.ring.ns/1000, f.reg.calls, f.reg.ns/1000, f.fast.calls, f.fast.ns/1000,
        f.fast_bytes, f.misses, f.invalidate.calls, f.invalidate.ns/1000, f.invalidate_bytes,
        f.prim.ns/1000, f.rt.ns/1000, f.bind.ns/1000, f.ranges.ns/1000, f.lock.ns/1000,
        f.upload.ns/1000, f.opening.ns/1000, f.submit.ns/1000, f.replay.ns/1000,
        f.queue.ns/1000, f.submit.calls, f.upload.calls, f.ranges.calls,
        int(__builtin_strcmp(HARBOUR_BENCH, "phases30") == 0));
  }
#ifdef HARBOUR_SUBMIT
  detail::report(end);
#endif
  last = end;
  last_cpu = cpu;
  f = {};
}
}  // namespace harbour
