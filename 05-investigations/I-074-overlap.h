#pragma once
#include <cstdint>

// Offline screen only. Never use a negative result to bypass a Vulkan barrier.
namespace harbour_overlap {
struct Reads {
  static constexpr uint64_t limit = 1ull << 29;
  struct Range { uint32_t begin, end; bool index; };
  Range list[16]{};
  unsigned count{}, draws{};
  bool unknown{};
  void clear() { count=draws=0; unknown=false; }
  void add(uint64_t start, uint64_t size, bool index=false) {
    if (!size || start>=limit || size>limit-start) { unknown=true; return; }
    for (unsigned i=0;i<count;++i) {
      const auto& r=list[i];
      if (r.index==index && r.begin<=start && r.end>=start+size) return;
    }
    if (count==16) { unknown=true; return; }
    list[count++]={uint32_t(start),uint32_t(start+size),index};
  }
  unsigned check(uint64_t start, uint64_t size) const {
    if (unknown || !draws || !count || !size || start>=limit || size>limit-start) return 4;
    unsigned mask=0;
    for (unsigned i=0;i<count;++i) {
      const auto& r=list[i];
      if (start<r.end && r.begin<start+size) mask|=r.index ? 2 : 1;
    }
    return mask;
  }
};
struct Trial {
  Reads reads;
  unsigned mask{}, batches{};
  void begin() { mask=batches=0; }
  template<class Ranges> void upload(const Ranges& ranges, unsigned shift) {
    if (++batches!=1 || ranges.empty() || shift>29) { mask|=4; return; }
    for (const auto& range : ranges)
      mask |= reads.check(uint64_t(range.first)<<shift, uint64_t(range.second)<<shift);
  }
};
}
