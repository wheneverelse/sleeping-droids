#pragma once
#include <android/log.h>
#include <array>
#include <cstdint>
#include <cstdio>

namespace harbour_signs {
struct Key {
  uint64_t modification;
  uint32_t mask;
  std::array<uint32_t, 8> signs;
  bool operator==(const Key& k) const {
    return modification == k.modification && mask == k.mask && signs == k.signs;
  }
};
struct Window {
  Key last{}, keys[32]{};
  unsigned counts[32]{}, size{}, n{}, changes{}, serial{};
  void add(uint64_t hash, const Key& key) {
    if ((serial || n) && !(last == key)) ++changes;
    last = key;
    unsigned i = 0;
    while (i < size && !(keys[i] == key)) ++i;
    if (i == size) keys[size++] = key;
    ++counts[i];
    if (++n != 32) return;
    ++serial;
    for (i = 0; i < size; ++i) {
      char hex[65];
      for (unsigned j = 0; j < 8; ++j)
        snprintf(hex + j * 8, 9, "%08x", keys[i].signs[j]);
      __android_log_print(ANDROID_LOG_ERROR, "HarbourSigns",
          "%016llx %u %u %u %u %016llx %08x %s",
          (unsigned long long)hash, serial, changes, size, counts[i],
          (unsigned long long)keys[i].modification, keys[i].mask, hex);
      counts[i] = 0;
    }
    n = size = changes = 0;
  }
};

template<class Shader, class Signs>
void observe(Shader* shader, uint64_t modification, const Signs& words) {
  constexpr uint64_t targets[] = {0x7efb5ed4feac42b2ULL, 0xe81e6c22e281a024ULL,
      0x44d5d67fec9a7470ULL, 0xa9a071effde06a9cULL, 0xb2d46241bf5bf01aULL};
  static thread_local Window windows[5];
  uint64_t hash = shader->ucode_data_hash();
  for (unsigned i = 0; i < 5; ++i) {
    if (hash != targets[i]) continue;
    Key key{modification, shader->GetUsedTextureMaskAfterTranslation(), {}};
    for (uint32_t bits = key.mask; bits; bits &= bits - 1) {
      unsigned slot = __builtin_ctz(bits);
      unsigned j = slot >> 2;
      key.signs[j] |= words[j] & (0xffu << (8 * (slot & 3)));
    }
    windows[i].add(hash, key);
    return;
  }
}
}
