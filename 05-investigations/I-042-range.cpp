// I-042. Synthetic CPU comparison. No guest data or Vulkan device required.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <span>
#include <time.h>
#include <utility>
#include <vector>

#define SCOPE_profile_cpu_f(...)
#define COUNT_profile_set(...)
namespace rex {
bool bit_scan_forward(uint64_t mask, uint32_t* bit) {
  if (!mask) return false;
  *bit = __builtin_ctzll(mask);
  return true;
}
}
using Range = std::pair<uint32_t, uint32_t>;
struct Model {
  static constexpr uint32_t kBufferSize = 512u << 20;
  static constexpr unsigned page_size_log2_ = 12;
  std::array<uint64_t, kBufferSize / 4096 / 64> system_page_flags_valid_;
  std::vector<Range> upload_ranges_;
  struct {
    std::recursive_mutex mutex;
    auto Acquire() { return std::unique_lock(mutex); }
  } global_critical_region_;
  bool EnsureHostGpuMemoryAllocated(uint32_t, uint32_t) { return true; }
  bool UploadRanges(const std::vector<Range>&) { return true; }
#include "range-bodies.inc"
};
#ifndef HARBOUR_PAGE_CHECK
using Method = bool (Model::*)(const Range*, size_t);
long long clock_ns() {
  timespec now{};
  clock_gettime(CLOCK_THREAD_CPUTIME_ID, &now);
  return now.tv_sec * 1000000000LL + now.tv_nsec;
}
__attribute__((noinline)) double run(Model& m, Method call, const std::vector<Range>& ranges) {
  long long start = clock_ns();
  for (int repeat = 0; repeat < 8; ++repeat) {
    for (auto& range : ranges) {
      if (!(m.*call)(&range, 1)) __builtin_trap();
    }
  }
  return double(clock_ns() - start) / (8 * ranges.size());
}
int main() {
  Model a, b;
  uint32_t state = 17;
  auto random = [&]() { return state = 1664525u * state + 1013904223u; };
  for (auto& word : a.system_page_flags_valid_) { word = uint64_t(random()) << 32; word |= random(); }
  b.system_page_flags_valid_ = a.system_page_flags_valid_;
  auto check = [&](const Range* p, size_t n) {
    a.upload_ranges_.clear();
    b.upload_ranges_.clear();
    if (a.baseline(p, n) != b.candidate(p, n) || a.upload_ranges_ != b.upload_ranges_)
      __builtin_trap();
  };
  check(nullptr, 1);
  for (Range r : {Range{0,0}, {UINT32_MAX,0}, {UINT32_MAX,2}, {Model::kBufferSize-1,1},
                  {Model::kBufferSize-1,2}, {262143,2}, {0,Model::kBufferSize}}) check(&r,1);
  std::vector<Range> requests;
  for (int i = 0; i < 10000; ++i) {
    Range batch[5];
    for (auto& r : batch) r = {random() % (Model::kBufferSize - 65536), random() % 65536};
    check(batch, 1);
    check(batch, i % 6);
    if (i < 7081) requests.push_back(batch[0]);
  }
  puts("equivalence passed");
  for (int resident : {0,1}) {
    if (resident) a.system_page_flags_valid_.fill(UINT64_MAX);
    for (int i = 0; i < 14; ++i) {
      double base, trial;
      if (i & 1) trial = run(a, &Model::candidate, requests);
      base = run(a, &Model::baseline, requests);
      if (!(i & 1)) trial = run(a, &Model::candidate, requests);
      if (i >= 2) printf("%d %.2f %.2f %.3f\n", resident, base, trial, (base-trial)*7081/1e6);
    }
  }
}
#endif
