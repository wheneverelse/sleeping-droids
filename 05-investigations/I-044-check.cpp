// Build beside I-042-range.cpp with original and patched RequestRanges bodies.
#define HARBOUR_PAGE_CHECK
namespace harbour_gpu {
struct {
  unsigned range_mode;
  struct {
    unsigned single_calls, single_fast, pairs_fast;
    unsigned long long duplicate_bytes, avoided_bytes;
  } work;
} probe{};
}
#include "I-042-range.cpp"
#include <set>

int main() {
  Model model;
  model.system_page_flags_valid_.fill(0);
  Range same[] = {{16, 16}, {96, 16}};
  if (!model.baseline(same, 2) || model.upload_ranges_ != std::vector<Range>{{0,1},{0,1}})
    return 1;
  auto check = [&](const Range* ranges, size_t count) {
    std::set<unsigned> expected, seen;
    for (size_t i = 0; i < count; ++i) {
      auto [base, size] = ranges[i];
      if (!size) continue;
      for (unsigned p = base >> 12; p <= (base + size - 1) >> 12; ++p) {
        if (!(model.system_page_flags_valid_[p >> 6] & (uint64_t(1) << (p & 63))))
          expected.insert(p);
      }
    }
    model.upload_ranges_.clear();
    if (!model.candidate(ranges, count)) __builtin_trap();
    for (auto [base, size] : model.upload_ranges_) {
      for (unsigned p=base; p<base+size; ++p)
        if (!seen.insert(p).second) __builtin_trap();
    }
    if (expected != seen) __builtin_trap();
    auto reference = model.upload_ranges_;
    for (unsigned mode : {3u, 4u}) {
      harbour_gpu::probe.range_mode = mode;
      model.upload_ranges_.clear();
      if (!model.device(ranges, count) || model.upload_ranges_ != reference) __builtin_trap();
    }
  };
  check(same, 2);
  if (harbour_gpu::probe.work.duplicate_bytes != 8192 ||
      harbour_gpu::probe.work.avoided_bytes != 8192 ||
      harbour_gpu::probe.work.pairs_fast != 1) return 2;
  for (unsigned mode : {3u, 4u}) {
    harbour_gpu::probe.range_mode = mode;
    Range invalid[] = {{0,16}, {Model::kBufferSize-1,2}};
    if (model.device(invalid,2)) return 3;
    Range empty[] = {{UINT32_MAX,0},{1,0}};
    if (!model.device(empty,2)) return 4;
  }
  Range overlaps[] = {{262150,3}, {262154,8192}, {262140,8}, {8192,0}, {8192,70}};
  check(overlaps,5);
  uint32_t state = 17;
  auto random = [&]() { return state = 1664525u * state + 1013904223u; };
  for (int i=0; i<20000; ++i) {
    for (size_t word=0; word<4; ++word) {
      uint64_t hi = random();
      model.system_page_flags_valid_[word] = (hi << 32) | random();
    }
    Range inputs[16];
    uint32_t base = random() % 800000;
    for (auto& pair : inputs) pair = {base + random()%65536, random()%12288};
    check(inputs, i%16+1);
  }
  puts("Duplicate reproduced. Page union passed 20002 cases.");
}
