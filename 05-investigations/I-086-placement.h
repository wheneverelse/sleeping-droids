#pragma once
// Process-local experiment for the Odin 3 command thread. Never change CPU clocks.
namespace harbour_placement {
struct Trigger {
  unsigned streak{}, cooldown{};
  bool observe(int core, long long elapsed, long long cpu) {
    if (cooldown) { --cooldown; streak = 0; return false; }
    if (core < 0 || core >= 6 || elapsed < 35000000 || elapsed > 100000000 ||
        cpu < 28000000 || cpu > elapsed + 100000) {
      streak = 0;
      return false;
    }
    if (++streak < 2) return false;
    streak = 0;
    cooldown = 30;
    return true;
  }
};
}
#ifdef __ANDROID__
#include <android/log.h>
#include <sched.h>
#include <sys/system_properties.h>
#include <cstring>
#include <time.h>

namespace harbour_placement {
inline long long ns(clockid_t clock) {
  timespec t{};
  if (clock_gettime(clock, &t)) return 0;
  return t.tv_sec * 1000000000LL + t.tv_nsec;
}
inline void sample(unsigned long long frame) {
  static thread_local const bool enabled = [] {
    char value[PROP_VALUE_MAX]{};
    return __system_property_get("debug.harbour.place",value)==1 && value[0]=='1' &&
           __system_property_get("ro.product.model",value)>0 && !std::strcmp(value,"Odin3 Portal");
  }();
  if (!enabled) return;
  static thread_local long long last_wall{}, last_cpu{};
  static thread_local Trigger trigger;
  auto wall = ns(CLOCK_MONOTONIC), cpu = ns(CLOCK_THREAD_CPUTIME_ID);
  int core = sched_getcpu();
  const auto elapsed = wall-last_wall, busy = cpu-last_cpu;
  last_wall = wall;
  last_cpu = cpu;
  if (frame%120==0)
    __android_log_print(ANDROID_LOG_ERROR,"HarbourPlace","sample=%llu core=%d",frame,core);
  if (!trigger.observe(core,elapsed,busy)) return;
  cpu_set_t saved{}, fast{};
  if (sched_getaffinity(0,sizeof(saved),&saved)) return;
  // Never broaden a pre-existing restriction or try to bring cores online.
  if (CPU_COUNT(&saved)!=8) return;
  for (int i=0;i<8;++i) if (!CPU_ISSET(i,&saved)) return;
  CPU_SET(6,&fast);
  CPU_SET(7,&fast);
  if (sched_setaffinity(0,sizeof(fast),&fast)) return;
  const int moved = sched_getcpu();
  // Return the original mask immediately, before submitting any more work.
  int restored = sched_setaffinity(0,sizeof(saved),&saved);
  if (restored) restored = sched_setaffinity(0,sizeof(saved),&saved);
  __android_log_print(ANDROID_LOG_ERROR,"HarbourPlace",
      "move=%llu from=%d to=%d restore=%d elapsed=%lld busy=%lld cost=%lld",
      frame,core,moved,restored,elapsed,busy,ns(CLOCK_MONOTONIC)-wall);
}
}
#endif
