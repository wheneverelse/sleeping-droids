#pragma once
#include <atomic>
#include <chrono>
#include <cstdint>

namespace harbour_handoff {
inline int64_t now_us() {
  using namespace std::chrono;
  return duration_cast<microseconds>(steady_clock::now().time_since_epoch()).count();
}

// The presenter owns three mailbox slots. Claim the stamp while the consumer
// lock still pins the slot. Repaints and overwritten frames contribute nothing.
inline std::atomic<int64_t> published[3]{};
inline int64_t claim(uint32_t slot) {
  return published[slot].exchange(0, std::memory_order_relaxed);
}

// One exchange per sample keeps sum and count coherent across threads.
// 40 bits for microseconds, 24 for count. Drop stale lifecycle intervals.
constexpr uint64_t unit = uint64_t{1} << 40;
inline std::atomic<uint64_t> totals{};
inline void finish(int64_t start, int64_t end) {
  if (!start || end < start || end - start >= 10000000) return;
  totals.fetch_add(unit + (end - start), std::memory_order_relaxed);
}
inline int64_t take_mean_us() {
  uint64_t sample = totals.exchange(0, std::memory_order_relaxed);
  return sample < unit ? -1 : int64_t((sample % unit) / (sample / unit));
}
}
