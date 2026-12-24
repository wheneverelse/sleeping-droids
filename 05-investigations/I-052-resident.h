#pragma once
#include <atomic>
#include <cstdint>

// One instance per shared buffer. Writers already hold the memory mutex.
// Only the graphics command thread reads the hint. A miss always takes the
// normal lock. Ignore GPU-written pages and requests spanning multiple words.
class HarbourResident {
  static constexpr uint32_t words = (1u << 29) / 4096 / 64;
  std::atomic<uint64_t> bits[words]{};
  // Only touched by writers under the original global lock.
  uint8_t cooldown[words]{};
 public:
  static_assert(std::atomic<uint64_t>::is_always_lock_free);
  void reset() {
    for (auto& b : bits) b.store(0, std::memory_order_release);
  }
  void advance() {
    reset();
    for (auto& age : cooldown) if (age) --age;
  }
  void invalidate(uint32_t i) {
    if (i >= words) return;
    bits[i].store(0, std::memory_order_release);
    cooldown[i] = 16;
  }
  void publish(uint32_t i, uint64_t valid, uint64_t gpu) {
    if (i < words && !cooldown[i]) bits[i].store(valid & ~gpu, std::memory_order_release);
  }
  bool hit(uint32_t first, uint32_t last) const {
    uint32_t i = first >> 6;
    if (first > last || i >= words || i != (last >> 6)) return false;
    uint64_t mask = (UINT64_MAX << (first & 63)) & (UINT64_MAX >> (63 - (last & 63)));
    return (bits[i].load(std::memory_order_acquire) & mask) == mask;
  }
};
