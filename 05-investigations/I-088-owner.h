#pragma once
#include <atomic>
#include <cstdint>
#include <time.h>

namespace harbour_owner {
using Tick = unsigned long long;
static_assert(std::atomic<Tick>::is_always_lock_free);
struct State {
  std::atomic<unsigned> stage{}, mode{};
  std::atomic<Tick> bridged{}, gaps[6]{};
  std::atomic<Tick> callbacks{}, invalidate{}, permissions{}, pages{}, changes{};
};
extern __attribute__((visibility("default"))) State state;
inline Tick now() {
  timespec t{};
  clock_gettime(CLOCK_MONOTONIC,&t);
  return t.tv_sec*1000000000ULL+t.tv_nsec;
}
// Within PhysicalHeap::TriggerCallbacks, while the recursive lock is owned.
struct Scope {
  unsigned saved=state.stage.exchange(1,std::memory_order_relaxed);
  Tick start=now();
  bool changed{};
  void permissions(unsigned pages) {
    auto t=now();
    state.invalidate.fetch_add(t-start,std::memory_order_relaxed);
    state.callbacks.fetch_add(1,std::memory_order_relaxed);
    state.pages.fetch_add(pages,std::memory_order_relaxed);
    state.stage.store(2,std::memory_order_relaxed);
    start=t;
    changed=true;
  }
  ~Scope() {
    if (changed) state.permissions.fetch_add(now()-start,std::memory_order_relaxed);
    state.stage.store(saved,std::memory_order_relaxed);
  }
};
// Only a single missing bit between two watched pages in the same guest page.
inline bool bridge(unsigned i, unsigned last, uint64_t watched) {
  if (i>=last || !(i&15) || (i&15)==15) return false;
  return ((watched >> ((i&63)-1)) & 7)==5;
}
inline unsigned bucket(unsigned previous, unsigned next, bool eligible) {
  if (!eligible) return 5;
  if (previous/16!=next/16) return 4;
  unsigned gap=next-previous-1;
  return gap==1 ? 0 : gap<=3 ? 1 : gap<=7 ? 2 : 3;
}
inline void clamp(unsigned mode, unsigned lo, unsigned hi, unsigned& first, unsigned& last) {
  const unsigned width=mode==5?32:mode==6?16:0;
  if (!width) return;
  const unsigned lower=lo & ~(width-1), upper=hi | (width-1);
  if (first<lower) first=lower;
  if (last>upper) last=upper;
}
}
