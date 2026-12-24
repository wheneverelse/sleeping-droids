#pragma once
#ifdef HARBOUR_WAIT
#include "harbour_wait.h"
#endif
#ifdef HARBOUR_ALIAS
#include "../harbour_alias.h"
#endif
#ifdef HARBOUR_TEXTURE
#include "harbour_texture.h"
#endif
#ifdef HARBOUR_ORIGINS
#include "harbour_origins.h"
#endif
#ifdef HARBOUR_OVERLAP
#include "harbour_overlap.h"
#ifdef HARBOUR_FETCH_BOUNDS
#include "harbour_fetch.h"
#endif
#endif
#include <unordered_map>
#include <time.h>
#include <android/log.h>
#include <rex/ui/vulkan/device.h>

#ifdef HARBOUR_SLICES
#include "harbour_slices.h"
#endif

// Diagnostic build only. All access on the Vulkan command processor thread.
namespace harbour_gpu {
using Device = rex::ui::vulkan::VulkanDevice;
#ifdef HARBOUR_FOCUS
// Fixed gameplay still uses the same memory path, without timing each range.
#ifdef HARBOUR_FIXED_PLAY
struct Wall {
  static constexpr long long now() { return 0; }
  explicit Wall(long long&) {}
};
#else
struct Wall {
  static long long now() {
    timespec t{};
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000000000LL + t.tv_nsec;
  }
  long long& total;
  long long begin;
  explicit Wall(long long& sum) : total(sum), begin(now()) {}
  ~Wall() { total += now() - begin; }
};
#endif
#endif
struct Work {
#ifdef HARBOUR_OVERLAP
#ifdef HARBOUR_PACKET
#ifdef HARBOUR_FETCH_BOUNDS
#ifdef HARBOUR_MERGE
  unsigned merge_mode{}, merge_candidates{}, merged{};
#endif
  uint64_t fetch_dst{};
  harbour_fetch::Draw fetch_draw{};
  harbour_fetch::Histogram fetch_hist[2]{};
#endif
  uint64_t prior_vs{};
  struct Packet { unsigned reason[9]{}; uint64_t first{}; unsigned hits{}; } packet[2]{};
#endif
  harbour_overlap::Trial overlap{};
  struct Screen {
    unsigned uploaded{}, rejected{}, unknown{}, vertex{}, index{}, both{}, clear{};
    unsigned long long clear_bytes{};
  } screens[2]{};
#endif
#ifdef HARBOUR_LATE
  struct Late {
    unsigned draws{}, ready{}, index{}, vertex{}, both{}, other{}, direct{}, kept{}, resumed{};
    unsigned long long vertex_bytes{};
  } late[3]{};
#endif
#ifdef HARBOUR_ALIAS
  harbour_alias::Group alias{};
#endif
#ifdef HARBOUR_FOCUS
  long long range_wall{}, lock_wall{}, upload_wall{}, valid_wall{}, watch_wall{};
#endif
#ifdef HARBOUR_PAGES
  unsigned long long duplicate_bytes{}, avoided_bytes{};
  unsigned pairs_fast{};
#endif
#ifdef HARBOUR_RANGE
  unsigned range_mode{}, single_calls{}, single_fast{}, vertex_ranges{}, saved_calls{};
#endif
#ifdef HARBOUR_DRAW_CPU
  unsigned draw_mode{}, attempts{}, samples{}, copies{};
  long long cpu[11]{};
#endif
#ifdef HARBOUR_DIRECT_IMAGE
  unsigned direct_mode{}, image_loads{};
#ifdef HARBOUR_DISPLAY
  unsigned display_mode{}, display_loads{};
#ifdef HARBOUR_SCREEN
  unsigned screen_mode{}, screen_writes{};
#endif
#endif
#ifdef HARBOUR_DEPTH8
  unsigned depth8_plan{}, depth8_on{}, depth8_loads{};
  unsigned zplan{}, zon{}, zwrites{};
#ifdef HARBOUR_VECTOR
  unsigned vector_mode{}, vector_depth{}, vector_color{};
#ifdef HARBOUR_LINEAR_STORE
  unsigned linear_stores{};
#endif
#endif
#endif
#ifdef HARBOUR_WIDE_IMAGE
  unsigned wide_loads{};
#ifdef HARBOUR_FUSED
  unsigned fused_mode{}, fused{};
#ifdef HARBOUR_RGBA
  unsigned rgba_mode{}, rgba{};
#endif
#endif
#endif
#endif
#ifdef HARBOUR_LOADERS
  unsigned loader_mode{}, loads64{}, loads32{};
#endif
#ifdef HARBOUR_INDEX
  unsigned mode{}, direct{}, direct_bytes{};
#ifdef HARBOUR_READY_INDEX
  unsigned ready_candidates{}, ready_draws{}, ready_kept{};
#endif
#ifdef HARBOUR_RETRY
  unsigned retry_mode{}, retry_plan{}, probed{}, busy{}, blocked{};
#endif
#ifdef HARBOUR_RESIDENT
  unsigned resident_mode{}, resident_hits{}, resident_changed{}, resident_mismatch{};
#endif
#ifdef HARBOUR_AHEAD
  unsigned ahead_mode{}, expanded{}, extra{};
#endif
#endif
  unsigned draws = 0, passes = 0, small = 0, large = 0, current = 0;
  unsigned uploads = 0, breaks = 0, resumed = 0, tiny = 0;
  unsigned long long bytes = 0;
  const void* target = nullptr;
  VkRenderPass pass = VK_NULL_HANDLE;
  bool pending = false;
  void enter(const void* next, VkRenderPass next_pass) {
    resumed += pending && target == next && pass == next_pass;
    pending = false;
    target = next;
    pass = next_pass;
  }
  void upload(uint64_t size, unsigned before) {
    ++uploads;
#ifdef HARBOUR_ORIGINS
    harbour_origins::upload(size, passes != before);
#endif
    bytes += size;
    if (passes != before) {
      ++breaks;
      tiny += size <= 16384;
      pending = true;
    }
  }
  void draw() { ++draws; ++current; }
  void end() {
#ifdef HARBOUR_OVERLAP
    overlap.reads.clear();
#endif
    ++passes;
    small += current <= 4;
    large += current >= 32;
    current = 0;
  }
};
struct Slot {
#ifdef HARBOUR_ORIGINS
  harbour_origins::Batch origins;
#endif
#ifdef HARBOUR_SLICES
  Slices slices;
#endif
  VkQueryPool pool = VK_NULL_HANDLE;
  uint64_t frame = 0;
  long long issue = 0;
#ifdef HARBOUR_WAIT
  harbour_wait::Sample waits{};
#endif
#ifdef HARBOUR_MULTI
  long long issue_cpu{}, replay_ns{}, replay_cpu{}, submit_ns{}, submit_cpu{};
#endif
  bool closing = false;
  Work work;
};
struct Probe {
#ifdef HARBOUR_RANGE
  unsigned range_mode{};
#endif
#ifdef HARBOUR_DRAW_CPU
  unsigned draw_mode{}, random_state = 2718281;
#endif
#ifdef HARBOUR_DIRECT_IMAGE
  unsigned direct_mode{};
#ifdef HARBOUR_DISPLAY
  bool display_on{};
#ifdef HARBOUR_SCREEN
  bool screen_on{};
#endif
#endif
#ifdef HARBOUR_DEPTH8
  unsigned depth8_plan{}, depth8_on{};
  unsigned zplan{}, zon{};
#ifdef HARBOUR_VECTOR
  unsigned vector_mode{};
#endif
#endif
#ifdef HARBOUR_FUSED
  unsigned fused_mode{};
#ifdef HARBOUR_RGBA
  unsigned rgba_mode{};
#endif
#endif
#endif
#ifdef HARBOUR_LOADERS
  unsigned loader_mode{};
#endif
#ifdef HARBOUR_INDEX
#ifdef HARBOUR_MERGE
  unsigned merge_mode{};
#endif
  bool private_indices = false;
#ifdef HARBOUR_RETRY
  unsigned retry_mode{}, retry_plan{}, frame_draws{}, last_draws{};
#endif
#ifdef HARBOUR_RESIDENT
  unsigned resident_mode{};
#endif
#ifdef HARBOUR_AHEAD
  unsigned ahead{};
#endif
#endif
  Work work;
  std::unordered_map<VkCommandBuffer, Slot> slots;
  PFN_vkCmdWriteTimestamp write = nullptr;
  PFN_vkGetQueryPoolResults read = nullptr;
  uint64_t mask = 0;
  double period = 0;
  VkDevice owner = VK_NULL_HANDLE;

  void init(const Device* gpu) {
    owner = gpu->device();
    const auto& fn = gpu->vulkan_instance()->functions();
    auto physical = gpu->physical_device();
    uint32_t count = 0;
    fn.vkGetPhysicalDeviceQueueFamilyProperties(physical, &count, nullptr);
    std::vector<VkQueueFamilyProperties> families(count);
    fn.vkGetPhysicalDeviceQueueFamilyProperties(physical, &count, families.data());
    auto family = gpu->queue_family_graphics_compute();
    if (family >= count) return;
    unsigned bits = families[family].timestampValidBits;
    VkPhysicalDeviceProperties props{};
    fn.vkGetPhysicalDeviceProperties(physical, &props);
    period = props.limits.timestampPeriod;
    write = reinterpret_cast<PFN_vkCmdWriteTimestamp>(fn.vkGetDeviceProcAddr(owner, "vkCmdWriteTimestamp"));
    read = reinterpret_cast<PFN_vkGetQueryPoolResults>(fn.vkGetDeviceProcAddr(owner, "vkGetQueryPoolResults"));
    mask = write && read && period > 0 && bits && bits <= 64 ? UINT64_MAX >> (64 - bits) : 0;
    __android_log_print(ANDROID_LOG_ERROR, "HarbourGPU", "bits=%u period_ns=%.8f supported=%d", bits, period, int(mask != 0));
  }
  void begin(const Device* gpu, VkCommandBuffer cmd, uint64_t frame, bool closing) {
#ifdef HARBOUR_PLACE
    if (closing) harbour_placement::sample(frame);
#endif
    if (owner != gpu->device()) init(gpu);
    Slot& slot = slots[cmd];
    slot.work = work;
#ifdef HARBOUR_MERGE
    slot.work.merge_mode=merge_mode;
#endif
#ifdef HARBOUR_RANGE
    slot.work.range_mode = range_mode;
#endif
#ifdef HARBOUR_DRAW_CPU
    slot.work.draw_mode = draw_mode;
#endif
#ifdef HARBOUR_DIRECT_IMAGE
    slot.work.direct_mode = direct_mode;
#ifdef HARBOUR_DISPLAY
    slot.work.display_mode = unsigned(display_on);
#ifdef HARBOUR_SCREEN
    slot.work.screen_mode = unsigned(screen_on);
#endif
#endif
#ifdef HARBOUR_DEPTH8
    slot.work.depth8_plan = depth8_plan;
    slot.work.depth8_on = depth8_on;
    slot.work.zplan = zplan;
    slot.work.zon = zon;
#ifdef HARBOUR_VECTOR
    slot.work.vector_mode = vector_mode;
#endif
#endif
#ifdef HARBOUR_FUSED
    slot.work.fused_mode = fused_mode;
#ifdef HARBOUR_RGBA
    slot.work.rgba_mode = rgba_mode;
#endif
#endif
#endif
#ifdef HARBOUR_LOADERS
    slot.work.loader_mode = loader_mode;
#endif
#ifdef HARBOUR_INDEX
    slot.work.mode = unsigned(private_indices);
#ifdef HARBOUR_RETRY
    slot.work.retry_mode = retry_mode;
    slot.work.retry_plan = retry_plan;
    frame_draws += work.draws;
    if (closing) {
      last_draws = frame_draws;
      frame_draws = 0;
    }
#endif
#ifdef HARBOUR_RESIDENT
    slot.work.resident_mode = resident_mode;
#endif
#ifdef HARBOUR_AHEAD
    slot.work.ahead_mode = ahead;
#endif
#endif
#ifdef HARBOUR_ORIGINS
    slot.origins = harbour_origins::batch;
    harbour_origins::batch = {};
#endif
    work = {};
#ifdef HARBOUR_GUARD
    slot.work.alias.events = harbour_alias::callbacks.exchange(0, std::memory_order_relaxed);
    work.alias.plan = slot.work.alias.plan;
    work.alias.width = slot.work.alias.width;
#endif
    slot.frame = frame;
    slot.closing = closing;
    if (!mask) return;
    if (!slot.pool) {
      VkQueryPoolCreateInfo info{};
      info.sType = VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO;
      info.queryType = VK_QUERY_TYPE_TIMESTAMP;
      info.queryCount = 2;
#ifdef HARBOUR_SLICES
      info.queryCount += Slices::queries;
#endif
      if (gpu->functions().vkCreateQueryPool(owner, &info, nullptr, &slot.pool) != VK_SUCCESS) {
        slot.pool = VK_NULL_HANDLE;
        __android_log_print(ANDROID_LOG_ERROR, "HarbourGPU", "query allocation failed");
        return;
      }
    }
    gpu->functions().vkCmdResetQueryPool(cmd, slot.pool, 0, 2);
    write(cmd, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, slot.pool, 0);
#ifdef HARBOUR_SLICES
    slot.slices = {};
#ifdef HARBOUR_FIXED_PLAY
    // No rotating pass timestamps during normal play.
    if (false) {
#elif defined(HARBOUR_EDGES)
    if (slot.work.draws >= 256 && frame % 5 == 0) {
#else
    if (slot.work.draws >= 2000 && frame % 5 == 0) {
#endif
      gpu->functions().vkCmdResetQueryPool(cmd, slot.pool, 2, Slices::queries);
      replay = &slot.slices;
      replay->active = true;
      replay->phase = (frame / 5) % Slices::stride;
      replay->stamp = write;
      replay->pool = slot.pool;
    }
#endif
  }
  void end(VkCommandBuffer cmd) {
#ifdef HARBOUR_SLICES
#ifdef HARBOUR_GAPS
    if (replay) replay->close_gap(cmd);
#endif
#ifdef HARBOUR_NINE
    if (replay && replay->pending) replay->mark8(cmd,1);
#endif
#ifdef HARBOUR_TEXTURE
    harbour_texture::pending.clear();
#endif
    replay = nullptr;
#endif
    Slot& s = slots.at(cmd);
    if (s.pool) write(cmd, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, s.pool, 1);
  }
  void retire(VkCommandBuffer cmd, uint64_t serial) {
    const Slot& s = slots.at(cmd);
#ifdef HARBOUR_LATE
    if (s.work.late[0].draws || s.work.late[1].draws || s.work.late[2].draws) {
      char line[512];
      size_t pos = std::snprintf(line,sizeof(line),"late=%llu",(unsigned long long)serial);
      for (const auto& r : s.work.late) {
        int n=std::snprintf(line+pos,sizeof(line)-pos," %u,%u,%u,%u,%u,%u,%u,%u,%u,%llu",
            r.draws,r.ready,r.index,r.vertex,r.both,r.other,r.direct,r.kept,r.resumed,r.vertex_bytes);
        if(n<=0 || size_t(n)>=sizeof(line)-pos)break;
        pos+=size_t(n);
      }
#ifdef HARBOUR_OVERLAP
      for (const auto& r : s.work.screens) {
        int n=std::snprintf(line+pos,sizeof(line)-pos," %u,%u,%u,%u,%u,%u,%u,%llu",
            r.uploaded,r.rejected,r.unknown,r.vertex,r.index,r.both,r.clear,r.clear_bytes);
        if(n<=0 || size_t(n)>=sizeof(line)-pos)break;
        pos+=size_t(n);
      }
#endif
      __android_log_write(ANDROID_LOG_ERROR,"HarbourGPU",line);
#ifdef HARBOUR_PACKET
#ifdef HARBOUR_FETCH_BOUNDS
      if(s.work.fetch_hist[0].hits || s.work.fetch_hist[1].hits) {
        pos=std::snprintf(line,sizeof(line),"fetchbounds=%llu",(unsigned long long)serial);
        for (const auto& r : s.work.fetch_hist) {
          int n=std::snprintf(line+pos,sizeof(line)-pos," %u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u",
              r.hits,r.automatic,r.small,r.wide,r.other,r.invalid,r.constants,r.high,r.overlap94,
              r.overlap95,r.both,r.clear,r.first_div,r.first_bias,r.same);
          if(n<=0 || size_t(n)>=sizeof(line)-pos)break;
          pos+=size_t(n);
        }
        __android_log_write(ANDROID_LOG_ERROR,"HarbourGPU",line);
      }
#endif
      pos=std::snprintf(line,sizeof(line),"packet=%llu",(unsigned long long)serial);
      for (const auto& r : s.work.packet) {
        const auto& v=r.reason;
        int n=std::snprintf(line+pos,sizeof(line)-pos," %u,%u,%u,%u,%u,%u,%u,%u,%u,%llx,%u",
            v[0],v[1],v[2],v[3],v[4],v[5],v[6],v[7],v[8],(unsigned long long)r.first,r.hits);
        if(n<=0 || size_t(n)>=sizeof(line)-pos)break;
        pos+=size_t(n);
      }
      __android_log_write(ANDROID_LOG_ERROR,"HarbourGPU",line);
#endif
    }
#endif
#ifdef HARBOUR_ORIGINS
    s.origins.report(serial);
#endif
    uint64_t ticks[2]{};
    bool ok = s.pool && read(owner, s.pool, 0, 2, sizeof(ticks), ticks,
                             sizeof(uint64_t), VK_QUERY_RESULT_64_BIT) == VK_SUCCESS;
#ifdef HARBOUR_SLICES
    if (ok) s.slices.report(serial, ticks[0], ticks[1], mask, period, read, owner);
#endif
    long long ns = ok ? static_cast<long long>(((ticks[1] - ticks[0]) & mask) * period) : -1;
#ifdef HARBOUR_POLL
    char poll_line[2048];
    int written = std::snprintf(poll_line, sizeof(poll_line),
#else
    __android_log_print(ANDROID_LOG_ERROR, "HarbourGPU",
#endif
      "serial=%llu frame=%llu close=%d issue=%lld ns=%lld draws=%u passes=%u small=%u large=%u"
      " uploads=%u bytes=%llu breaks=%u resumed=%u tiny=%u"
#ifdef HARBOUR_MERGE
      " mergeMode=%u mergeCandidates=%u merged=%u"
#endif
#ifdef HARBOUR_INDEX
      " indexMode=%u direct=%u privateBytes=%u"
#ifdef HARBOUR_READY_INDEX
      " readyCandidates=%u readyDraws=%u readyKept=%u"
#endif
#ifdef HARBOUR_RETRY
      " retryMode=%u retryPlan=%u probed=%u busy=%u blocked=%u"
#endif
#ifdef HARBOUR_RESIDENT
      " residentMode=%u hits=%u changed=%u mismatch=%u"
#endif
#ifdef HARBOUR_AHEAD
      " aheadMode=%u expanded=%u extra=%u"
#endif
#ifdef HARBOUR_DIRECT_IMAGE
      " directMode=%u imageLoads=%u"
#ifdef HARBOUR_DISPLAY
      " displayMode=%u displayLoads=%u"
#ifdef HARBOUR_SCREEN
      " screenMode=%u screenWrites=%u"
#endif
#endif
#ifdef HARBOUR_DEPTH8
      " depth8Plan=%u depth8On=%u depth8Loads=%u zPlan=%u zOn=%u zWrites=%u"
#ifdef HARBOUR_VECTOR
      " vectorMode=%u vectorDepth=%u vectorColor=%u"
#ifdef HARBOUR_LINEAR_STORE
      " linearStores=%u"
#endif
#endif
#endif
#ifdef HARBOUR_WIDE_IMAGE
      " wideLoads=%u"
#ifdef HARBOUR_FUSED
      " fusedMode=%u fused=%u"
#ifdef HARBOUR_RGBA
      " rgbaMode=%u rgba=%u"
#ifdef HARBOUR_MULTI
      " issueCpu=%lld replayNs=%lld replayCpu=%lld submitNs=%lld submitCpu=%lld"
#ifdef HARBOUR_WAIT
      " ringNs=%lld ringCpu=%lld regNs=%lld regCpu=%lld fenceNs=%lld fenceCpu=%lld schedOk=%u queuedNs=%llu"
#ifdef HARBOUR_POLL
      " pollMode=%u memWait=%u regWait=%u misses=%u sleeps=%u sleepUs=%llu contended=%u recovered=%u lockNs=%llu"
      " invHits=%u permHits=%u invWait=%llu permWait=%llu callbacks=%llu invTotal=%llu permTotal=%llu unwatch=%llu changes=%llu bridged=%llu gapOne=%llu gapThree=%llu gapSeven=%llu gapLong=%llu gapCross=%llu gapOther=%llu ownerMode=%u"
#endif
#endif
#ifdef HARBOUR_RANGE
      " rangeMode=%u singleCalls=%u singleFast=%u vertexRanges=%u savedCalls=%u"
#ifdef HARBOUR_PAGES
      " duplicateBytes=%llu avoidedBytes=%llu pairsFast=%u"
#ifdef HARBOUR_FIXED_GUARD
      " watchWidth=%u watchExtra=%u watchEvents=%u watchCalls=%u watchPages=%u"
#endif
#if defined(HARBOUR_FOCUS) && !defined(HARBOUR_FIXED_PLAY)
      " rangeWall=%lld lockWall=%lld uploadWall=%lld validWall=%lld watchWall=%lld"
#ifdef HARBOUR_ALIAS
      " aVisits=%u aCalls=%u aLock=%lld aProtect=%lld"
      " cVisits=%u cCalls=%u cLock=%lld cProtect=%lld"
      " eVisits=%u eCalls=%u eLock=%lld eProtect=%lld"
#ifdef HARBOUR_NEIGHBOURS
#ifdef HARBOUR_GUARD
#ifdef HARBOUR_GUARD_LITE
      " guardSpan=31"
#endif
      " guardPlan=%u guardWidth=%u guardExtra=%u guardEvents=%u"
#endif
      " aPages=%u aSingles=%u aSame=%u aForward=%u aBackward=%u aNear=%u aOverlap=%u aRecent=%u aTouchNs=%lld"
#endif
#endif
#endif
#endif
#endif
#ifdef HARBOUR_DRAW_CPU
      " drawMode=%u attempts=%u samples=%u copies=%u setupCpu=%lld primitiveCpu=%lld"
      " samplerCpu=%lld textureCpu=%lld targetCpu=%lld pipelineCpu=%lld dynamicCpu=%lld"
      " bindingCpu=%lld emitCpu=%lld copyCpu=%lld clockCpu=%lld"
#endif
#endif
#endif
#endif
#endif
#endif
#ifdef HARBOUR_LOADERS
      " loaderMode=%u loads64=%u loads32=%u"
#endif
#endif
      ,
      (unsigned long long)serial, (unsigned long long)s.frame, int(s.closing), s.issue, ns,
      s.work.draws, s.work.passes, s.work.small, s.work.large,
      s.work.uploads, s.work.bytes, s.work.breaks, s.work.resumed, s.work.tiny
#ifdef HARBOUR_MERGE
      , s.work.merge_mode, s.work.merge_candidates, s.work.merged
#endif
#ifdef HARBOUR_INDEX
      , s.work.mode, s.work.direct, s.work.direct_bytes
#ifdef HARBOUR_READY_INDEX
      , s.work.ready_candidates, s.work.ready_draws, s.work.ready_kept
#endif
#ifdef HARBOUR_RETRY
      , s.work.retry_mode, s.work.retry_plan, s.work.probed, s.work.busy, s.work.blocked
#endif
#ifdef HARBOUR_RESIDENT
      , s.work.resident_mode, s.work.resident_hits, s.work.resident_changed, s.work.resident_mismatch
#endif
#ifdef HARBOUR_AHEAD
      , s.work.ahead_mode, s.work.expanded, s.work.extra
#endif
#ifdef HARBOUR_DIRECT_IMAGE
      , s.work.direct_mode, s.work.image_loads
#ifdef HARBOUR_DISPLAY
      , s.work.display_mode, s.work.display_loads
#ifdef HARBOUR_SCREEN
      , s.work.screen_mode, s.work.screen_writes
#endif
#endif
#ifdef HARBOUR_DEPTH8
      , s.work.depth8_plan, s.work.depth8_on, s.work.depth8_loads, s.work.zplan, s.work.zon, s.work.zwrites
#ifdef HARBOUR_VECTOR
      , s.work.vector_mode, s.work.vector_depth, s.work.vector_color
#ifdef HARBOUR_LINEAR_STORE
      , s.work.linear_stores
#endif
#endif
#endif
#ifdef HARBOUR_WIDE_IMAGE
      , s.work.wide_loads
#ifdef HARBOUR_FUSED
      , s.work.fused_mode, s.work.fused
#ifdef HARBOUR_RGBA
      , s.work.rgba_mode, s.work.rgba
#ifdef HARBOUR_MULTI
      , s.issue_cpu, s.replay_ns, s.replay_cpu, s.submit_ns, s.submit_cpu
#ifdef HARBOUR_WAIT
      , s.waits.ring.wall, s.waits.ring.cpu, s.waits.reg.wall, s.waits.reg.cpu
      , s.waits.fence.wall, s.waits.fence.cpu, s.waits.valid, s.waits.queued
#ifdef HARBOUR_POLL
      , harbour_wait::policy(), s.waits.memory, s.waits.registers, s.waits.misses, s.waits.sleeps, s.waits.requested
      , s.waits.contended, s.waits.recovered, s.waits.lock_ns
      , s.waits.owner[1], s.waits.owner[2], s.waits.spent[1], s.waits.spent[2]
      , s.waits.callbacks, s.waits.invalid, s.waits.permissions, s.waits.pages, s.waits.changes, s.waits.bridged
      , s.waits.gaps[0], s.waits.gaps[1], s.waits.gaps[2], s.waits.gaps[3], s.waits.gaps[4], s.waits.gaps[5], harbour_owner::state.mode.load(std::memory_order_relaxed)
#endif
#endif
#ifdef HARBOUR_RANGE
      , s.work.range_mode, s.work.single_calls, s.work.single_fast
      , s.work.vertex_ranges, s.work.saved_calls
#ifdef HARBOUR_PAGES
      , s.work.duplicate_bytes, s.work.avoided_bytes, s.work.pairs_fast
#ifdef HARBOUR_FIXED_GUARD
      , s.work.alias.width, s.work.alias.extra, s.work.alias.events
      , s.work.alias.heaps[0].calls, s.work.alias.heaps[0].pages
#endif
#if defined(HARBOUR_FOCUS) && !defined(HARBOUR_FIXED_PLAY)
      , s.work.range_wall, s.work.lock_wall, s.work.upload_wall, s.work.valid_wall, s.work.watch_wall
#ifdef HARBOUR_ALIAS
      , s.work.alias.heaps[0].visits, s.work.alias.heaps[0].calls, s.work.alias.heaps[0].lock, s.work.alias.heaps[0].protect
      , s.work.alias.heaps[1].visits, s.work.alias.heaps[1].calls, s.work.alias.heaps[1].lock, s.work.alias.heaps[1].protect
      , s.work.alias.heaps[2].visits, s.work.alias.heaps[2].calls, s.work.alias.heaps[2].lock, s.work.alias.heaps[2].protect
#ifdef HARBOUR_NEIGHBOURS
#ifdef HARBOUR_GUARD
      , s.work.alias.plan, s.work.alias.width, s.work.alias.extra, s.work.alias.events
#endif
      , s.work.alias.heaps[0].pages, s.work.alias.heaps[0].singles, s.work.alias.heaps[0].same
      , s.work.alias.heaps[0].forward, s.work.alias.heaps[0].backward, s.work.alias.heaps[0].nearby
      , s.work.alias.heaps[0].overlap, s.work.alias.heaps[0].recent, s.work.alias.heaps[0].touching_ns
#endif
#endif
#endif
#endif
#endif
#ifdef HARBOUR_DRAW_CPU
      , s.work.draw_mode, s.work.attempts, s.work.samples, s.work.copies
      , s.work.cpu[0], s.work.cpu[1], s.work.cpu[2], s.work.cpu[3], s.work.cpu[4]
      , s.work.cpu[5], s.work.cpu[6], s.work.cpu[7], s.work.cpu[8], s.work.cpu[9], s.work.cpu[10]
#endif
#endif
#endif
#endif
#endif
#endif
#ifdef HARBOUR_LOADERS
      , s.work.loader_mode, s.work.loads64, s.work.loads32
#endif
#endif
    );
#ifdef HARBOUR_POLL
    __android_log_write(ANDROID_LOG_ERROR,"HarbourGPU",
        written>0 && size_t(written)<sizeof(poll_line) ? poll_line : "serial=overflow");
#endif
  }
  void release(const Device* gpu, VkCommandBuffer cmd) {
    auto it = slots.find(cmd);
    if (it == slots.end()) return;
    if (it->second.pool) gpu->functions().vkDestroyQueryPool(gpu->device(), it->second.pool, nullptr);
    slots.erase(it);
  }
};
inline thread_local Probe probe;
#ifdef HARBOUR_DRAW_CPU
// Sample about one draw in 32 to avoid phase locking with repeated scenes.
// Copies are rare enough to time every call. Spans are charged at each checkpoint.
struct DrawSample {
  static long long now() {
    timespec t{};
    clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t);
    return t.tv_sec * 1000000000LL + t.tv_nsec;
  }
  long long start{};
  unsigned phase{};
  explicit DrawSample(bool copy) {
    if (!probe.draw_mode) return;
    if (copy) {
      ++probe.work.copies;
      phase = 9;
    } else {
      ++probe.work.attempts;
      auto& x = probe.random_state;
      x ^= x << 13;
      x ^= x >> 17;
      x ^= x << 5;
      if (x & 31) return;
      ++probe.work.samples;
    }
    const auto calibration = now();
    start = now();
    probe.work.cpu[10] += start - calibration;
  }
  void next(unsigned index) {
    if (!start) return;
    auto end = now();
    probe.work.cpu[phase] += end - start;
    phase = index;
    start = end;
  }
  ~DrawSample() { next(0); }
};
#endif
}  // namespace harbour_gpu
