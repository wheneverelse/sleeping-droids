#pragma once
#include <unordered_map>
#include <android/log.h>
#include <rex/ui/vulkan/device.h>

#ifdef HARBOUR_SLICES
#include "harbour_slices.h"
#endif

// Diagnostic build only. All access on the Vulkan command processor thread.
namespace harbour_gpu {
using Device = rex::ui::vulkan::VulkanDevice;
struct Work {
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
    bytes += size;
    if (passes != before) {
      ++breaks;
      tiny += size <= 16384;
      pending = true;
    }
  }
  void draw() { ++draws; ++current; }
  void end() {
    ++passes;
    small += current <= 4;
    large += current >= 32;
    current = 0;
  }
};
struct Slot {
#ifdef HARBOUR_SLICES
  Slices slices;
#endif
  VkQueryPool pool = VK_NULL_HANDLE;
  uint64_t frame = 0;
  long long issue = 0;
  bool closing = false;
  Work work;
};
struct Probe {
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
    if (owner != gpu->device()) init(gpu);
    Slot& slot = slots[cmd];
    slot.work = work;
    work = {};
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
    if (slot.work.draws >= 2000 && frame % 5 == 0) {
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
    replay = nullptr;
#endif
    Slot& s = slots.at(cmd);
    if (s.pool) write(cmd, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, s.pool, 1);
  }
  void retire(VkCommandBuffer cmd, uint64_t serial) {
    const Slot& s = slots.at(cmd);
    uint64_t ticks[2]{};
    bool ok = s.pool && read(owner, s.pool, 0, 2, sizeof(ticks), ticks,
                             sizeof(uint64_t), VK_QUERY_RESULT_64_BIT) == VK_SUCCESS;
#ifdef HARBOUR_SLICES
    if (ok) s.slices.report(serial, ticks[0], ticks[1], mask, period, read, owner);
#endif
    long long ns = ok ? static_cast<long long>(((ticks[1] - ticks[0]) & mask) * period) : -1;
    __android_log_print(ANDROID_LOG_ERROR, "HarbourGPU",
      "serial=%llu frame=%llu close=%d issue=%lld ns=%lld draws=%u passes=%u small=%u large=%u"
      " uploads=%u bytes=%llu breaks=%u resumed=%u tiny=%u",
      (unsigned long long)serial, (unsigned long long)s.frame, int(s.closing), s.issue, ns,
      s.work.draws, s.work.passes, s.work.small, s.work.large,
      s.work.uploads, s.work.bytes, s.work.breaks, s.work.resumed, s.work.tiny);
  }
  void release(const Device* gpu, VkCommandBuffer cmd) {
    auto it = slots.find(cmd);
    if (it == slots.end()) return;
    if (it->second.pool) gpu->functions().vkDestroyQueryPool(gpu->device(), it->second.pool, nullptr);
    slots.erase(it);
  }
};
inline thread_local Probe probe;
}  // namespace harbour_gpu
