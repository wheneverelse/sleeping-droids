#pragma once
#include <cstdint>
namespace harbour_ahead {
// Return the original length on overflow, an empty request, or an already
// aligned end. Do not leave the 64 KiB guest page containing the last byte.
constexpr uint32_t length(uint32_t start, uint32_t size) {
  constexpr uint32_t limit = 1u << 29;
  if (!size || start >= limit || size > limit - start) return size;
  uint32_t end = start + size;
  uint32_t next = (end + 4095u) & ~4095u;
  uint32_t bound = (end + 65535u) & ~65535u;
  if (next == bound) return size;
  return (bound - next > 32768u ? next + 32768u : bound) - start;
}
}
