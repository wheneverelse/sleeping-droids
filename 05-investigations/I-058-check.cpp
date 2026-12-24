// Host-only checks for neighbourhood classification and guard bounds.
#define HARBOUR_NEIGHBOURS 1
#define HARBOUR_GUARD 1
#include "I-048-alias.h"
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <random>
#include <utility>
#include <vector>

int main() {
#ifndef HARBOUR_GUARD_LITE
  std::mt19937 rng(58);
  for (unsigned n = 0; n < 100; ++n) {
    harbour_alias::Counts counts{};
    std::vector<std::pair<unsigned, unsigned>> runs;
    unsigned near = 0, overlap = 0, direct = 0, recent = 0;
    for (unsigned j = 0; j < 1000; ++j) {
      unsigned start = rng() % 30, end = start + 1 + rng() % 4;
      bool hit = false;
      for (auto k = j > 8 ? j - 8 : 0; k < j; ++k) {
        auto [a,b] = runs[k];
        int gap = std::max(int(a) - int(end), int(start) - int(b));
        hit |= gap == 0;
        if (k + 1 == j) {
          near += gap >= 1 && gap <= 4;
          overlap += gap < 0;
          direct += gap == 0;
        }
      }
      runs.emplace_back(start, end);
      recent += hit;
      ++counts.visits;
      counts.observe(start, end);
      { harbour_alias::Protect timer(&counts); }
      assert(counts.calls == runs.size() && counts.nearby == near &&
             counts.overlap == overlap && counts.forward + counts.backward == direct &&
             counts.recent == recent && !counts.same);
    }
  }
#endif
  for (unsigned plan = 0; plan <= 4; ++plan) {
    for (unsigned frame = 0; frame < 248; ++frame) {
      unsigned width = harbour_alias::width_for(plan, frame);
#ifdef HARBOUR_GUARD_LITE
      bool trial = (frame % 124 >= 31 && frame % 124 < 93);
#else
      bool trial = frame % 40 >= 20;
#endif
      assert(width == (plan && trial == bool(plan % 2) ? (plan <= 2 ? 4u : 2u) : 0u));
      if (!width) continue;
      for (unsigned first = 0; first < 64; ++first) {
        for (unsigned last = first; last / 16 == first / 16; ++last) {
          unsigned a = first & ~(width-1), b = last | (width-1);
          assert(a/16 == first/16 && b/16 == last/16 && a <= first && b >= last);
          uint64_t bits = ((uint64_t(1) << (b-a+1))-1) << (a&63);
          for (unsigned p = 0; p < 64; ++p)
            assert(bool(bits & (uint64_t(1) << p)) == (p >= a && p <= b));
        }
      }
    }
  }
}
