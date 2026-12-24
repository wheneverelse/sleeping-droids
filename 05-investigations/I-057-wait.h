#pragma once
#ifdef HARBOUR_POLL
#include "../harbour_owner.h"
#endif
#include <cstdio>
#include <fcntl.h>
#include <unistd.h>
#include <time.h>

namespace harbour_wait {
inline long long stamp(clockid_t id) {
  timespec t{};
  return clock_gettime(id, &t) ? 0 : t.tv_sec * 1000000000LL + t.tv_nsec;
}
struct Counter { long long wall{}, cpu{}; };
struct Sample {
  Counter ring, reg, fence;
  unsigned long long queued{};
  unsigned valid{};
  unsigned memory{}, registers{}, misses{}, sleeps{};
  unsigned long long requested{}, lock_ns{};
  unsigned contended{}, recovered{};
  unsigned owner[3]{};
  unsigned long long spent[3]{}, callbacks{}, invalid{}, permissions{}, pages{}, changes{}, bridged{}, gaps[6]{};
};
inline thread_local Sample pending;
struct Timer {
  Counter& out;
  long long start = stamp(CLOCK_MONOTONIC), cpu = stamp(CLOCK_THREAD_CPUTIME_ID);
  explicit Timer(Counter& counter) : out(counter) {}
  ~Timer() {
    out.cpu += stamp(CLOCK_THREAD_CPUTIME_ID) - cpu;
    out.wall += stamp(CLOCK_MONOTONIC) - start;
  }
};
inline Sample take() {
  Sample result = pending;
  pending = {};
#ifdef HARBOUR_POLL
  auto& state=harbour_owner::state;
  result.callbacks=state.callbacks.load(std::memory_order_relaxed);
  result.invalid=state.invalidate.load(std::memory_order_relaxed);
  result.permissions=state.permissions.load(std::memory_order_relaxed);
  result.pages=state.pages.load(std::memory_order_relaxed);
  for (unsigned i=0;i<6;++i) result.gaps[i]=state.gaps[i].load(std::memory_order_relaxed);
  result.bridged=state.bridged.load(std::memory_order_relaxed);
  result.changes=state.changes.load(std::memory_order_relaxed);
#endif
  struct Reader {
    int fd = open("/proc/thread-self/schedstat", O_RDONLY | O_CLOEXEC);
    ~Reader() { if (fd >= 0) close(fd); }
  };
  static thread_local Reader reader;
  char buf[128]{};
  unsigned long long run = 0;
  if (reader.fd >= 0 && pread(reader.fd, buf, sizeof(buf)-1, 0) > 0)
    result.valid = std::sscanf(buf, "%llu %llu", &run, &result.queued) == 2;
  return result;
}
}  // namespace harbour_wait
