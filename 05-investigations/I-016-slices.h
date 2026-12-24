#pragma once
#include <cstdio>

namespace harbour_gpu {
struct Slices {
  static constexpr unsigned limits = 8;
  struct Totals {
    unsigned draws = 0, passes = 0, dispatches = 0, copies = 0;
    unsigned calls[7]{};
    uint64_t groups[7]{};
    uint64_t vertices = 0;
  } count, marks[limits + 1];
  unsigned cuts = 0;
  bool active = false;
  PFN_vkCmdWriteTimestamp stamp = nullptr;
  VkQueryPool pool = VK_NULL_HANDLE;

  #include "harbour_pairs.h"
  void dispatch(unsigned kind, uint32_t x, uint32_t y, uint32_t z) {
    ++count.dispatches;
    ++count.calls[kind];
    count.groups[kind] += uint64_t(x) * y * z;
  }
  void draw(uint64_t elements) {
#ifdef HARBOUR_PASSMAP
    observe(elements);
#endif
    ++count.draws;
    count.vertices += elements;
  }
  void finish_pass(VkCommandBuffer cmd) {
#ifdef HARBOUR_PASSMAP
    end_pass(cmd);
#endif
    ++count.passes;
    if (cuts == limits || count.draws < 256 * (cuts + 1)) return;
    marks[cuts++] = count;
    stamp(cmd, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, pool, cuts + 1);
  }
  void report(uint64_t serial, uint64_t first, uint64_t last, uint64_t mask,
              double period, PFN_vkGetQueryPoolResults read, VkDevice device) const {
    uint64_t ticks[limits + 1]{};
    if (!active || !cuts || read(device, pool, 2, cuts, cuts * sizeof(uint64_t), ticks,
        sizeof(uint64_t), VK_QUERY_RESULT_64_BIT) != VK_SUCCESS) return;
    report_pairs(serial, mask, period, read, device);
    ticks[cuts] = last;
    char line[3072]{};
    size_t pos = 0;
    for (unsigned i = 0; i <= cuts; ++i) {
      auto& m = i < cuts ? marks[i] : count;
      int n = std::snprintf(line + pos, sizeof(line) - pos, " %llu,%u,%u,%llu,%u,%u",
          (unsigned long long)(((ticks[i] - first) & mask) * period), m.draws, m.passes,
          (unsigned long long)m.vertices, m.dispatches, m.copies);
      if (n < 0 || size_t(n) >= sizeof(line) - pos) return;
      pos += size_t(n);
      for (unsigned k = 0; k < 7; ++k) {
        int extra = std::snprintf(line + pos, sizeof(line) - pos, ",%u,%llu",
            m.calls[k], (unsigned long long)m.groups[k]);
        if (extra < 0 || size_t(extra) >= sizeof(line) - pos) return;
        pos += size_t(extra);
      }
    }
    __android_log_print(ANDROID_LOG_ERROR, "HarbourGPU", "slices=%llu%s",
                        (unsigned long long)serial, line);
  }
};
inline thread_local Slices* replay = nullptr;
}
