#pragma once
#include <time.h>
#ifdef HARBOUR_GUARD
#include <atomic>
#endif

#ifdef HARBOUR_FIXED_GUARD
#include <sys/system_properties.h>
#endif
namespace harbour_alias {
#ifdef HARBOUR_FIXED_GUARD
// Freeze the width at first use. A watch may outlive the frame that created it.
inline unsigned fixed_width() {
  static const unsigned width = [] {
    char value[PROP_VALUE_MAX]{};
    if (__system_property_get("debug.harbour.watch", value) != 1) return 0u;
    return value[0] == '4' ? 4u : value[0] == '2' ? 2u : 0u;
  }();
  return width;
}
#endif
struct Counts {
  long long lock{}, protect{};
  unsigned visits{}, calls{};
#ifdef HARBOUR_NEIGHBOURS
  unsigned first[8]{}, limit[8]{}, last_visit{};
  unsigned pages{}, singles{}, same{}, forward{}, backward{}, nearby{}, overlap{}, recent{};
  long long touching_ns{};
  bool touching{};
  void observe(unsigned begin, unsigned end) {
    pages += end - begin;
#ifdef HARBOUR_GUARD_LITE
    return;
#endif
    singles += end == begin + 1;
    touching = false;
    bool found = false;
    for (unsigned j = 0; j < calls && j < 8; ++j) {
      unsigned index = (calls - j - 1) & 7;
      unsigned a = first[index], b = limit[index];
      found |= begin == b || end == a;
      if (j) continue;
      same += last_visit == visits;
      forward += begin == b;
      backward += end == a;
      touching = begin == b || end == a;
      nearby += (begin > b && begin - b <= 4) || (a > end && a - end <= 4);
      overlap += begin < b && end > a;
    }
    recent += found;
    first[calls & 7] = begin;
    limit[calls & 7] = end;
    last_visit = visits;
  }
#endif
};
#ifdef HARBOUR_GUARD
extern __attribute__((visibility("default"))) std::atomic<unsigned> callbacks;
inline unsigned width_for(unsigned plan, unsigned long long frame) {
#ifdef HARBOUR_GUARD_LITE
  const auto phase = (frame / 31) & 3;
  return plan && plan <= 4 && (phase == 1 || phase == 2) == bool(plan & 1)
      ? (plan <= 2 ? 4 : 2) : 0;
#else
  return plan && plan <= 4 && ((frame / 20) & 1) == (plan & 1) ? (plan <= 2 ? 4 : 2) : 0;
#endif
}
#endif
struct Group {
#ifdef HARBOUR_GUARD
#ifdef HARBOUR_FIXED_GUARD
  unsigned width{fixed_width()}, extra{}, events{}, plan{};
#else
  unsigned width{}, extra{}, events{}, plan{};
#endif
#endif
  Counts heaps[3]{};
};
extern __attribute__((visibility("default"))) thread_local Group* active;
struct Scope {
  Group* previous = active;
  explicit Scope(Group& g) { active = &g; }
  ~Scope() { active = previous; }
};
inline long long now() {
#ifdef HARBOUR_GUARD_LITE
  return 0;
#else
  timespec t{};
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec * 1000000000LL + t.tv_nsec;
#endif
}
struct Protect {
  Counts* counts;
  long long start;
  explicit Protect(Counts* c) : counts(c), start(c ? now() : 0) {}
  ~Protect() {
    if (counts) {
      auto elapsed = now() - start;
      counts->protect += elapsed;
#ifdef HARBOUR_NEIGHBOURS
      if (counts->touching) counts->touching_ns += elapsed;
#endif
      ++counts->calls;
    }
  }
};
}
