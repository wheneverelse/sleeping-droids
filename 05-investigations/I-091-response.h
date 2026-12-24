#pragma once
// Diagnostic only. Two busy closes on the slow cluster precede intervention.
namespace harbour_response {
struct Gate {
  unsigned streak{}, cooldown{};
  bool observe(int core, long long wall, long long cpu) {
    if (cooldown) { --cooldown; streak=0; return false; }
    if (core<0 || core>5 || wall<33500000 || wall>45000000 ||
        cpu<27000000 || cpu>wall+100000) { streak=0; return false; }
    if (++streak<2) return false;
    streak=0;
    cooldown=30;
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
inline long long stamp(clockid_t clock) {
  timespec t{};
  return clock_gettime(clock,&t) ? 0 : t.tv_sec*1000000000LL+t.tv_nsec;
}
struct Response {
  cpu_set_t original{};
  unsigned long long until{};
  bool disabled{};
  bool release(unsigned long long frame) {
    int result=sched_setaffinity(0,sizeof(original),&original);
    cpu_set_t actual{};
    bool ok=!result && !sched_getaffinity(0,sizeof(actual),&actual) && CPU_EQUAL(&actual,&original);
    __android_log_print(ANDROID_LOG_ERROR,"HarbourPlace","end=%llu ok=%d",frame,int(ok));
    if (ok) until=0;
    else disabled=true;
    return ok;
  }
  ~Response() { if (until) sched_setaffinity(0,sizeof(original),&original); }
};
inline void sample(unsigned long long frame) {
  static thread_local const unsigned mode=[] {
    char value[PROP_VALUE_MAX]{};
    if (__system_property_get("ro.product.model",value)<=0 || std::strcmp(value,"Odin3 Portal") ||
        __system_property_get("debug.harbour.place",value)!=1 || value[0]<'2' || value[0]>'4') return 0u;
    return unsigned(value[0]-'0');
  }();
  if (!mode) return;
  static thread_local Response r;
  static thread_local harbour_response::Gate gate;
  static thread_local long long last{},used{},origin{};
  auto now=stamp(CLOCK_MONOTONIC), cpu=stamp(CLOCK_THREAD_CPUTIME_ID);
  if (!origin) origin=now;
  auto elapsed=now-last, busy=cpu-used;
  last=now;
  used=cpu;
  int core=sched_getcpu();
  if (r.until && frame>=r.until) r.release(frame);
  if (r.disabled || now-origin<125000000000LL) return;
  __android_log_print(ANDROID_LOG_ERROR,"HarbourPlace",
      "tick=%llu mode=%u core=%d wall=%lld cpu=%lld",frame,mode,core,elapsed,busy);
  if (!gate.observe(core,elapsed,busy) || r.until) return;
  if (sched_getaffinity(0,sizeof(r.original),&r.original) || CPU_COUNT(&r.original)!=8) return;
  for (int i=0;i<8;i++) if (!CPU_ISSET(i,&r.original)) return;
  if (mode==4) {
    __android_log_print(ANDROID_LOG_ERROR,"HarbourPlace","shadow=%llu",frame);
    return;
  }
  cpu_set_t fast{};
  CPU_SET(6,&fast);
  CPU_SET(7,&fast);
  if (sched_setaffinity(0,sizeof(fast),&fast)) {
    __android_log_print(ANDROID_LOG_ERROR,"HarbourPlace","failed=%llu",frame);
    return;
  }
  r.until=frame+(mode==3?8:0);
  __android_log_print(ANDROID_LOG_ERROR,"HarbourPlace","begin=%llu to=%d cost=%lld",
                      frame,sched_getcpu(),stamp(CLOCK_MONOTONIC)-now);
  if (mode==2) r.release(frame);
}
}
#endif
