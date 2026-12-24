#pragma once
#include "harbour_compare.h"
#include <android/log.h>
#include <sys/system_properties.h>

namespace rex::graphics::vulkan {
namespace {
struct LayerProbe {
  VkBuffer buffer{};
  VkDeviceMemory memory{};
  void* mapping{};
  uint64_t pending = 0;
  uint32_t object = 0;
  unsigned samples = 0;
  harbour_check::History history{};
  bool enabled = false;

  void init() {
    char value[PROP_VALUE_MAX]{};
    __system_property_get("debug.harbour.texcheck", value);
    enabled = !std::strcmp(value, "1");
    __android_log_print(ANDROID_LOG_ERROR,"HarbourLayers","armed=%d",int(enabled));
  }
  void release(VulkanCommandProcessor& cp) {
    auto vd = cp.GetVulkanDevice();
    auto& fn = vd->functions();
    if (mapping) fn.vkUnmapMemory(vd->device(), memory);
    if (buffer) fn.vkDestroyBuffer(vd->device(), buffer, nullptr);
    if (memory) fn.vkFreeMemory(vd->device(), memory, nullptr);
    mapping = nullptr;
    buffer = VK_NULL_HANDLE;
    memory = VK_NULL_HANDLE;
    enabled = false;
    pending = samples = history.id = 0;
  }
  void error() {
    enabled = false;
    __android_log_print(ANDROID_LOG_ERROR,"HarbourLayers","readback failed");
  }
  void record(VulkanCommandProcessor& cp, VkBuffer source, VkDeviceSize offset, uint32_t id) {
    if (!enabled || pending || samples >= 96) return;
    if (!mapping) {
      auto vd = cp.GetVulkanDevice();
      if (!ui::vulkan::util::CreateDedicatedAllocationBuffer(
              vd, harbour_check::bytes, VK_BUFFER_USAGE_TRANSFER_DST_BIT,
              ui::vulkan::util::MemoryPurpose::kReadback, buffer, memory)) return error();
      if (vd->functions().vkMapMemory(vd->device(), memory, 0, VK_WHOLE_SIZE, 0,
                                      &mapping) != VK_SUCCESS) return error();
    }
    VkBufferCopy copy{offset, 0, harbour_check::bytes};
    cp.deferred_command_buffer().CmdVkCopyBuffer(source, buffer, 1, &copy);
    cp.PushBufferMemoryBarrier(buffer, 0, VK_WHOLE_SIZE, VK_PIPELINE_STAGE_TRANSFER_BIT,
        VK_PIPELINE_STAGE_HOST_BIT, VK_ACCESS_TRANSFER_WRITE_BIT, VK_ACCESS_HOST_READ_BIT);
    cp.SubmitBarriers(true);
    pending = cp.GetCurrentSubmission();
    object = id;
  }
  void retire(VulkanCommandProcessor& cp) {
    if (!enabled || !pending || pending > cp.GetCompletedSubmission()) return;
    auto vd = cp.GetVulkanDevice();
    VkMappedMemoryRange range{VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE};
    range.memory = memory;
    range.size = VK_WHOLE_SIZE;
    if (vd->functions().vkInvalidateMappedMemoryRanges(vd->device(),1,&range) != VK_SUCCESS)
      return error();
    const auto first = harbour_check::compare(mapping, mapping, true);
    harbour_check::Delta stale;
    bool matched = history.observe(object, mapping, stale);
    __android_log_print(ANDROID_LOG_ERROR,"HarbourLayers",
        "sample=%u submission=%llu object=%u firstMask=%u firstPixels=%u previous=%d staleMask=%u stalePixels=%u",
        ++samples, (unsigned long long)pending, object, first.mask, first.count,
        int(matched), stale.mask, stale.count);
    pending = 0;
  }
};
thread_local LayerProbe layer_probe;
}
}
