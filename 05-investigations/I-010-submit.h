#pragma once
#include <android/log.h>
#include <time.h>
#include <stdint.h>

namespace harbour::detail {
enum Step { setup, closeFrame, caches, flush, sparse, reset, begin, execute, endBuffer, queue, tail, count };
struct Sample {
  long long wall[count]{}, cpu[count]{};
  unsigned mode{}, buffers{}, breaks{}, restarts{}, dynamic{}, commands{}, draws{}, barriers{}, copies{},
      passes{}, binds{}, pipelines{}, dispatches{}, ends{}, indices{};
  uintptr_t target{}, pass{};
  bool uploading{}, pending{};
};
inline thread_local Sample sample;

inline long long stamp(clockid_t clock) {
  timespec t{};
  clock_gettime(clock, &t);
  return t.tv_sec * 1000000000LL + t.tv_nsec;
}
struct Submission {
  Step step = setup;
  long long wall = stamp(CLOCK_MONOTONIC), cpu = stamp(CLOCK_THREAD_CPUTIME_ID);
  void next(Step to) {
    auto w = stamp(CLOCK_MONOTONIC), c = stamp(CLOCK_THREAD_CPUTIME_ID);
    sample.wall[step] += w - wall;
    sample.cpu[step] += c - cpu;
    wall = w;
    cpu = c;
    step = to;
  }
  ~Submission() { next(setup); }
};

inline void report(long long end) {
  auto& s = sample;
#define HARBOUR_PAIR(x) s.wall[x]/1000, s.cpu[x]/1000
  __android_log_print(ANDROID_LOG_ERROR, "HarbourSubmit",
      "end=%lld setup=%lld,%lld close=%lld,%lld caches=%lld,%lld flush=%lld,%lld "
      "sparse=%lld,%lld reset=%lld,%lld begin=%lld,%lld execute=%lld,%lld "
      "endbuf=%lld,%lld queue=%lld,%lld tail=%lld,%lld buffers=%u breaks=%u "
      "restarts=%u dynamic=%u commands=%u draws=%u barriers=%u copies=%u passes=%u "
      "binds=%u pipelines=%u dispatches=%u ends=%u indices=%u mode=%u",
      end, HARBOUR_PAIR(setup), HARBOUR_PAIR(closeFrame), HARBOUR_PAIR(caches),
      HARBOUR_PAIR(flush), HARBOUR_PAIR(sparse), HARBOUR_PAIR(reset), HARBOUR_PAIR(begin),
      HARBOUR_PAIR(execute), HARBOUR_PAIR(endBuffer), HARBOUR_PAIR(queue), HARBOUR_PAIR(tail),
      s.buffers, s.breaks, s.restarts, s.dynamic, s.commands, s.draws, s.barriers, s.copies,
      s.passes, s.binds, s.pipelines, s.dispatches, s.ends, s.indices, s.mode);
#undef HARBOUR_PAIR
  s = {};
}
}  // namespace harbour::detail
