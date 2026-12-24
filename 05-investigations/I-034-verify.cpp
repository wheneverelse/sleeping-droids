// Standalone synthetic comparison. All Vulkan objects live until process exit.
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include "texture_load_32bpb_cs.h"
#include "texture_load_64bpb_cs.h"
#include "generated.h"

#define CHECK(call) do { VkResult r = (call); if (r != VK_SUCCESS) { \
  fprintf(stderr, "%s failed (%d)\n", #call, r); exit(1); } } while (0)

constexpr auto compute = VK_SHADER_STAGE_COMPUTE_BIT;
constexpr auto storage = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
constexpr uint32_t guard = 4096, capacity = 1216 * 704 * 8 + 2 * guard;
struct LoadConstants {
  uint32_t flags, guest_offset, guest_pitch, z_stride;
  uint32_t size[3], host_offset, host_pitch, height;
};
static_assert(sizeof(LoadConstants) == 40);

int main() {
  VkInstance instance;
  VkInstanceCreateInfo ic{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
  CHECK(vkCreateInstance(&ic, nullptr, &instance));
  uint32_t n = 0;
  CHECK(vkEnumeratePhysicalDevices(instance, &n, nullptr));
  std::vector<VkPhysicalDevice> devices(n);
  CHECK(vkEnumeratePhysicalDevices(instance, &n, devices.data()));
  VkPhysicalDevice gpu = VK_NULL_HANDLE;
  uint32_t family = 0;
  for (auto candidate : devices) {
    vkGetPhysicalDeviceQueueFamilyProperties(candidate, &n, nullptr);
    std::vector<VkQueueFamilyProperties> props(n);
    vkGetPhysicalDeviceQueueFamilyProperties(candidate, &n, props.data());
    for (family = 0; family < n; ++family)
      if (props[family].queueFlags & VK_QUEUE_COMPUTE_BIT) {
        gpu = candidate;
        break;
      }
    if (gpu) break;
  }
  if (!gpu) return fprintf(stderr, "No compute queue\n"), 1;
  float priority = 1;
  VkDeviceQueueCreateInfo qc{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
  qc.queueFamilyIndex = family;
  qc.queueCount = 1;
  qc.pQueuePriorities = &priority;
  VkDeviceCreateInfo dc{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
  dc.queueCreateInfoCount = 1;
  dc.pQueueCreateInfos = &qc;
  VkDevice dev;
  CHECK(vkCreateDevice(gpu, &dc, nullptr, &dev));
  VkQueue queue;
  vkGetDeviceQueue(dev, family, 0, &queue);

  VkDescriptorSetLayoutBinding binding{0, storage, 1, compute, nullptr};
  VkDescriptorSetLayoutCreateInfo lc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
  lc.bindingCount = 1;
  lc.pBindings = &binding;
  VkDescriptorSetLayout layouts[3];
  CHECK(vkCreateDescriptorSetLayout(dev, &lc, nullptr, layouts));
  layouts[1] = layouts[2] = layouts[0];
  VkPushConstantRange range{compute, 0, sizeof(LoadConstants)};
  VkPipelineLayoutCreateInfo pc{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
  pc.setLayoutCount = 2;
  pc.pSetLayouts = layouts;
  pc.pushConstantRangeCount = 1;
  pc.pPushConstantRanges = &range;
  VkPipelineLayout layout;
  CHECK(vkCreatePipelineLayout(dev, &pc, nullptr, &layout));

  VkDescriptorPoolSize count{storage, 3};
  VkDescriptorPoolCreateInfo poolInfo{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
  poolInfo.maxSets = 3;
  poolInfo.poolSizeCount = 1;
  poolInfo.pPoolSizes = &count;
  VkDescriptorPool pool;
  CHECK(vkCreateDescriptorPool(dev, &poolInfo, nullptr, &pool));
  VkDescriptorSetAllocateInfo alloc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
  alloc.descriptorPool = pool;
  alloc.descriptorSetCount = 3;
  alloc.pSetLayouts = layouts;
  VkDescriptorSet sets[3];
  CHECK(vkAllocateDescriptorSets(dev, &alloc, sets));

  VkPhysicalDeviceMemoryProperties mem;
  vkGetPhysicalDeviceMemoryProperties(gpu, &mem);
  constexpr auto flags = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
  uint8_t* data[3];  // Generic, specialized, shared input.
  for (unsigned i = 0; i < 3; ++i) {
    VkBufferCreateInfo bc{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    bc.size = capacity;
    bc.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
    VkBuffer buffer;
    CHECK(vkCreateBuffer(dev, &bc, nullptr, &buffer));
    VkMemoryRequirements req;
    vkGetBufferMemoryRequirements(dev, buffer, &req);
    uint32_t t = 0;
    while (t < mem.memoryTypeCount && (!(req.memoryTypeBits & (1u << t)) ||
           (mem.memoryTypes[t].propertyFlags & flags) != flags)) ++t;
    if (t == mem.memoryTypeCount) return fprintf(stderr, "No coherent memory\n"), 1;
    VkMemoryAllocateInfo ma{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    ma.allocationSize = req.size;
    ma.memoryTypeIndex = t;
    VkDeviceMemory memory;
    CHECK(vkAllocateMemory(dev, &ma, nullptr, &memory));
    CHECK(vkBindBufferMemory(dev, buffer, memory, 0));
    void* ptr;
    CHECK(vkMapMemory(dev, memory, 0, capacity, 0, &ptr));
    data[i] = static_cast<uint8_t*>(ptr);
    VkDescriptorBufferInfo info{buffer, 0, capacity};
    VkWriteDescriptorSet write{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
    write.dstSet = sets[i];
    write.descriptorType = storage;
    write.descriptorCount = 1;
    write.pBufferInfo = &info;
    vkUpdateDescriptorSets(dev, 1, &write, 0, nullptr);
  }
  uint32_t seed = 34;
  for (unsigned i = 0; i < capacity; ++i) {
    seed = seed * 1664525u + 1013904223u;
    data[2][i] = seed >> 24;
  }

  VkCommandPoolCreateInfo cc{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
  cc.queueFamilyIndex = family;
  VkCommandPool commands;
  CHECK(vkCreateCommandPool(dev, &cc, nullptr, &commands));
  VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
  ca.commandPool = commands;
  ca.commandBufferCount = 1;
  VkCommandBuffer cmd;
  CHECK(vkAllocateCommandBuffers(dev, &ca, &cmd));
  auto pipeline = [&](const auto& code) {
    VkShaderModuleCreateInfo sc{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
    sc.pCode = code;
    sc.codeSize = sizeof(code);
    VkComputePipelineCreateInfo ci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
    ci.layout = layout;
    ci.stage.sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
    ci.stage.stage = compute;
    ci.stage.pName = "main";
    CHECK(vkCreateShaderModule(dev, &sc, nullptr, &ci.stage.module));
    VkPipeline result;
    CHECK(vkCreateComputePipelines(dev, VK_NULL_HANDLE, 1, &ci, nullptr, &result));
    vkDestroyShaderModule(dev, ci.stage.module, nullptr);
    return result;
  };
  VkPipeline p32[] = {pipeline(texture_load_32bpb_cs), pipeline(harbour_loader32)};
  VkPipeline p64[] = {pipeline(texture_load_64bpb_cs), pipeline(harbour_loader64)};
  auto test = [&](uint32_t w, uint32_t h, uint32_t bits) {
    const uint32_t pitch = (w + 31) & ~31u, bytes = bits / 8;
    const uint32_t group = bits == 32 ? 32 : 16;
    LoadConstants c{bits == 32 ? 153u : 149u, guard, pitch, 0,
                    {w, h, 1}, guard, pitch * bytes, h};
    CHECK(vkResetCommandPool(dev, commands, 0));
    VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    CHECK(vkBeginCommandBuffer(cmd, &begin));
    vkCmdPushConstants(cmd, layout, compute, 0, sizeof(c), &c);
    for (unsigned i = 0; i < 2; ++i) {
      memset(data[i], 0xcd, capacity);
      for (unsigned y = 0; y < h; ++y)
        memset(data[i] + guard + y * c.host_pitch, i ? 0x55 : 0xaa, w * bytes);
      VkDescriptorSet pair[] = {sets[i], sets[2]};
      vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, layout, 0, 2, pair, 0, nullptr);
      vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, bits == 32 ? p32[i] : p64[i]);
      vkCmdDispatch(cmd, (w + group - 1) / group, (h + 31) / 32, 1);
    }
    VkMemoryBarrier barrier{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    barrier.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT;
    barrier.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
    vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, VK_PIPELINE_STAGE_HOST_BIT,
                         0, 1, &barrier, 0, nullptr, 0, nullptr);
    CHECK(vkEndCommandBuffer(cmd));
    VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    submit.commandBufferCount = 1;
    submit.pCommandBuffers = &cmd;
    CHECK(vkQueueSubmit(queue, 1, &submit, VK_NULL_HANDLE));
    CHECK(vkQueueWaitIdle(queue));

    bool changed[2] = {};
    for (unsigned j = 0; j < capacity; ++j) {
      bool pixel = j >= guard && j < guard + h * c.host_pitch &&
                   (j - guard) % c.host_pitch < w * bytes;
      unsigned a = data[0][j], b = data[1][j];
      if (a != b || (!pixel && a != 0xcd)) {
        fprintf(stderr, "FAIL %ux%u/%u %s byte %u generic=%02x specialized=%02x\n",
                w, h, bits, pixel ? "output" : "guard", j, a, b);
        return false;
      }
      changed[0] |= pixel && a != 0xaa;
      changed[1] |= pixel && b != 0x55;
    }
    if (!changed[0] || !changed[1]) {
      fprintf(stderr, "FAIL %ux%u/%u unchanged output\n", w, h, bits);
      return false;
    }
    printf("PASS %ux%u/%u (%u bytes plus guards)\n", w, h, bits, w * h * bytes);
    return true;
  };
  bool ok = test(1200, 704, 32);
  ok &= test(1200, 704, 64);
  ok &= test(600, 352, 32);
  return ok ? 0 : 1;
}
