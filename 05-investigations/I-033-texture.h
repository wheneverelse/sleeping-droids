#pragma once
#include <cstdint>
#include <vector>
#include <unordered_map>

namespace harbour_texture {
// IDs are process-local. Only the watch callback uses raw extents.
inline thread_local uint32_t generation, active, start, length;
struct Load {
  uint32_t id, width, height, format, shader, tiled, endian, level, max_level, convert;
  uint32_t groups, cause, resolve, age;
  uint32_t source{}, direct{};
};
inline uint32_t source_id(uint32_t page) {
  static thread_local std::unordered_map<uint32_t,uint32_t> ids;
  return ids.try_emplace(page, uint32_t(ids.size()+1)).first->second;
}
inline thread_local std::vector<Load> pending;
inline uint32_t tag(Load item) {
  if (pending.size() >= 65535) return 4;
  pending.push_back(item);
  return 4 | (uint32_t(pending.size()) << 8);
}
inline uint64_t reason(bool gpu, uint64_t base, uint64_t size) {
  if (!gpu) return 1;
  if (!active) return 2;
  const uint64_t end = uint64_t(start) + length;
  unsigned coverage = start <= base && end >= base + size ? 3 :
                      start < base + size && end > base ? 4 : 5;
  return (uint64_t(active) << 32) | coverage;
}
}
