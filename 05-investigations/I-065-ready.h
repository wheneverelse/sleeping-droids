#pragma once
#include <cstdint>
namespace harbour_ready {
inline bool eligible(bool open, bool writes, const uint32_t (&fetch)[3],
                     uint64_t low, uint64_t high) {
  const uint64_t mask = uint64_t(fetch[0]) | (uint64_t(fetch[1]) << 32);
  return open && !writes && !(mask & ~low) && !(uint64_t(fetch[2]) & ~high);
}
}
