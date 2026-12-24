#pragma once
#include <array>
#include <cstdint>
#include <cstring>

namespace harbour_check {
constexpr unsigned pixels = 128 * 128, layers = 6;
constexpr unsigned bytes = pixels * layers * sizeof(uint32_t);
struct Delta {
  unsigned mask = 0, count = 0;
};
inline Delta compare(const void* reference, const void* candidate, bool broadcast) {
  Delta result;
  auto a = static_cast<const unsigned char*>(reference);
  auto b = static_cast<const unsigned char*>(candidate);
  for (unsigned layer = 0; layer < layers; ++layer) {
    const auto left = a + layer * pixels * 4;
    const auto right = b + (broadcast ? 0 : layer * pixels * 4);
    if (!std::memcmp(left, right, pixels * 4)) continue;
    result.mask |= 1u << layer;
    for (unsigned i = 0; i < pixels; ++i)
      result.count += std::memcmp(left + i * 4, right + i * 4, 4) != 0;
  }
  return result;
}

struct History {
  std::array<unsigned char, bytes> image;
  uint32_t id = 0;
  bool observe(uint32_t object, const void* sample, Delta& stale) {
    bool matched = id && id == object;
    stale = matched ? compare(sample, image.data(), false) : Delta{};
    std::memcpy(image.data(), sample, bytes);
    id = object;
    return matched;
  }
};
}
