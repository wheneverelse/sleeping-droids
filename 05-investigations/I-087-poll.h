#pragma once
#include <sys/system_properties.h>

namespace harbour_wait {
inline unsigned policy() {
  static const unsigned mode=[] {
    char value[PROP_VALUE_MAX]{};
    if (__system_property_get("debug.harbour.poll",value)==1 &&
        value[0]>='1' && value[0]<='8') {
      const unsigned selected=unsigned(value[0]-'0');
#ifdef HARBOUR_POLL
      harbour_owner::state.mode.store(selected,std::memory_order_relaxed);
#endif
      return selected;
    }
    return 0u;
  }();
  return mode;
}
inline unsigned sleep_us(unsigned ms, bool memory, unsigned mode) {
  if (memory && ms==1 && (mode==1 || mode==4)) return 500;
  if (memory && ms==1 && mode==2) return 250;
  return ms*1000;
}
}

namespace harbour_wait {
template<typename Lock>
inline void acquire(Lock& lock, unsigned mode) {
  if (mode<3) { lock.lock(); return; }
  if (lock.try_lock()) return;
  auto start = stamp(CLOCK_MONOTONIC);
  ++pending.contended;
  unsigned stage=0;
#ifdef HARBOUR_POLL
  stage=harbour_owner::state.stage.load(std::memory_order_relaxed);
#endif
  ++pending.owner[stage];
  auto finish=[&] {
    auto elapsed=stamp(CLOCK_MONOTONIC)-start;
    pending.lock_ns+=elapsed;
    pending.spent[stage]+=elapsed;
  };
  if (mode==4) {
    for (int i=0; i<12; ++i) {
      if (lock.try_lock()) {
        ++pending.recovered;
        finish();
        return;
      }
    }
  }
  lock.lock();
  finish();
}
}
