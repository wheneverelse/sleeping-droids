#pragma once
#include <android/log.h>
#include <cstdio>
#include <cstdint>

namespace harbour_origins {
enum Source { other, vertex, index_buffer, texture, memexport, resolve, count };
struct Counts {
  unsigned requests{}, ranges{}, uploads{}, breaks{}, repeated{}, repeated_breaks{};
  unsigned long long bytes{};
};
struct Batch {
  Counts rows[count]{};
  void report(unsigned long long serial) const {
    char text[1024]{};
    size_t used = 0;
    for (const auto& r : rows) {
      int n = std::snprintf(text + used, sizeof(text) - used, " %u,%u,%u,%u,%u,%u,%llu",
          r.requests, r.ranges, r.uploads, r.breaks, r.repeated, r.repeated_breaks, r.bytes);
      if (n < 0 || size_t(n) >= sizeof(text) - used) return;
      used += n;
    }
    __android_log_print(ANDROID_LOG_ERROR, "HarbourGPU", "origins=%llu%s", serial, text);
  }
};
inline thread_local Batch batch;
inline thread_local Source source = other;
struct Tag {
  Source saved = source;
  explicit Tag(Source next) { source = next; }
  ~Tag() { source = saved; }
};
struct Draw {
  static inline thread_local Draw* current = nullptr;
  Draw* saved = current;
  unsigned seen = 0;
  Draw() { current = this; }
  ~Draw() { current = saved; }
};
inline void request(size_t ranges) {
  auto& r = batch.rows[source];
  ++r.requests;
  r.ranges += ranges;
}
inline void upload(uint64_t bytes, bool interrupted) {
  auto& r = batch.rows[source];
  ++r.uploads;
  r.bytes += bytes;
  r.breaks += interrupted;
  if (auto* draw = Draw::current) {
    unsigned bit = 1u << source;
    if (draw->seen & bit) {
      ++r.repeated;
      r.repeated_breaks += interrupted;
    }
    draw->seen |= bit;
  }
}
}  // namespace harbour_origins
