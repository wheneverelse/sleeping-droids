#pragma once
#include <android/log.h>
#include <cstdint>
#include <vector>

// Diagnostic only. Keep addresses private and discard the journal each frame.
namespace harbour_resolve {
struct Range { uint64_t base, start, end; };
struct Journal {
  bool active{};
  unsigned frame{}, loads{};
  std::vector<Range> writes;
  std::vector<const void*> owners;
  void begin(unsigned next, bool enabled) {
    if (active) {
      __android_log_print(ANDROID_LOG_ERROR, "HarbourResolve",
          "end f=%u count=%u loads=%u", frame, unsigned(writes.size()), loads);
    }
    active = enabled;
    frame = next;
    loads = 0;
    writes.clear();
    owners.clear();
  }
  unsigned owner(const void* ptr) {
    for (unsigned i = 0; i < owners.size(); ++i) if (owners[i] == ptr) return i + 1;
    owners.push_back(ptr);
    return unsigned(owners.size());
  }
  void read(uint64_t base, uint64_t size, unsigned width, unsigned height,
            unsigned bytes, unsigned pitch) {
    if (!active) return;
    unsigned overlaps = 0, latest = 0, covers = 0, same_base = 0;
    for (unsigned i = 0; i < writes.size(); ++i) {
      const auto& w = writes[i];
      if (w.start >= base + size || w.end <= base) continue;
      ++overlaps;
      latest = i + 1;
      covers = w.start <= base && w.end >= base + size;
      same_base = w.base == base;
    }
    __android_log_print(ANDROID_LOG_ERROR, "HarbourResolve",
        "read f=%u i=%u bytes=%u w=%u h=%u pitch=%u size=%u overlaps=%u latest=%u covers=%u same=%u age=%u",
        frame, ++loads, bytes, width, height, pitch, unsigned(size), overlaps, latest,
        covers, same_base, latest ? unsigned(writes.size()) - latest : 0);
  }
};
inline thread_local Journal trace;
}
