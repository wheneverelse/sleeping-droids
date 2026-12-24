// Standalone synthetic comparison. All Vulkan objects live until process exit.
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include "generated.h"
#ifdef HARBOUR_VERIFY_DISPLAY
#include "harbour_display32.h"
#endif

#ifdef HARBOUR_VERIFY64  // I-036
#include "texture_load_64bpb_cs.h"
constexpr auto& genericCode = texture_load_64bpb_cs;
constexpr auto& directCode = harbour_direct64;
constexpr uint32_t pixelBytes = 8, packedFlags = 149, groupWidth = 16;
constexpr auto imageFormat = VK_FORMAT_R16G16B16A16_UNORM;
constexpr auto viewFormat = VK_FORMAT_R16G16B16A16_UINT;
#else  // I-035
#include "texture_load_32bpb_cs.h"
constexpr auto& genericCode = texture_load_32bpb_cs;
constexpr auto& directCode = harbour_direct32;
constexpr uint32_t pixelBytes = 4, packedFlags = 153, groupWidth = 32;
constexpr auto imageFormat = VK_FORMAT_R8G8B8A8_UNORM;
constexpr auto viewFormat = VK_FORMAT_R32_UINT;
#endif

#define CHECK(call) do { VkResult r = (call); if (r != VK_SUCCESS) { \
  fprintf(stderr, "%s failed (%d)\n", #call, r); exit(1); } } while (0)

constexpr auto compute = VK_SHADER_STAGE_COMPUTE_BIT;
constexpr auto storage = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
constexpr uint32_t guard = 4096, capacity = 1280 * 736 * pixelBytes + 2 * guard;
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

  layouts[1] = layouts[0];
  binding.descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_IMAGE;
  CHECK(vkCreateDescriptorSetLayout(dev, &lc, nullptr, &layouts[2]));
  VkDescriptorSetLayout direct[] = {layouts[2], layouts[1]};
  VkPushConstantRange range{compute, 0, sizeof(LoadConstants)};
  VkPipelineLayoutCreateInfo pc{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
  pc.setLayoutCount = 2;
  pc.pSetLayouts = layouts;
  pc.pushConstantRangeCount = 1;
  pc.pPushConstantRanges = &range;
  VkPipelineLayout layout;
  CHECK(vkCreatePipelineLayout(dev, &pc, nullptr, &layout));

  VkPipelineLayout imageLayout;
  pc.pSetLayouts = direct;
  CHECK(vkCreatePipelineLayout(dev, &pc, nullptr, &imageLayout));

  VkDescriptorPoolSize counts[] = {{storage, 2}, {VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, 1}};
  VkDescriptorPoolCreateInfo poolInfo{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
  poolInfo.maxSets = 3;
  poolInfo.poolSizeCount = 2;
  poolInfo.pPoolSizes = counts;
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
  auto allocate = [&](VkMemoryRequirements req, VkMemoryPropertyFlags required) {
    uint32_t t = 0;
    while (t < mem.memoryTypeCount && (!(req.memoryTypeBits & (1u << t)) ||
           (mem.memoryTypes[t].propertyFlags & required) != required)) ++t;
    if (t == mem.memoryTypeCount) { fprintf(stderr, "No compatible memory\n"); exit(1); }
    VkMemoryAllocateInfo ma{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    ma.allocationSize = req.size;
    ma.memoryTypeIndex = t;
    VkDeviceMemory memory;
    CHECK(vkAllocateMemory(dev, &ma, nullptr, &memory));
    return memory;
  };
  uint8_t* data[3];  // Generic output, shared input, image readback.
  VkBuffer buffers[3];
  for (unsigned i = 0; i < 3; ++i) {
    VkBufferCreateInfo bc{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    bc.size = capacity;
    bc.usage = i == 2 ? VK_BUFFER_USAGE_TRANSFER_DST_BIT : VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
    VkBuffer& buffer = buffers[i];
    CHECK(vkCreateBuffer(dev, &bc, nullptr, &buffer));
    VkMemoryRequirements req;
    vkGetBufferMemoryRequirements(dev, buffer, &req);
    auto memory = allocate(req, flags);
    CHECK(vkBindBufferMemory(dev, buffer, memory, 0));
    void* ptr;
    CHECK(vkMapMemory(dev, memory, 0, capacity, 0, &ptr));
    data[i] = static_cast<uint8_t*>(ptr);
    if (i == 2) continue;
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
    data[1][i] = seed >> 24;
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
  auto pipeline = [&](VkPipelineLayout layout, const auto& code) {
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
  auto generic = pipeline(layout, genericCode);
  auto directPipeline = pipeline(imageLayout, directCode);

  auto test = [&](uint32_t w, uint32_t h, uint32_t flags = packedFlags) {
    LoadConstants c{flags, guard, (w + 31) & ~31u, 0, {w, h, 1}, 0, w * pixelBytes, h};
    VkImageCreateInfo ic{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
    ic.flags = VK_IMAGE_CREATE_MUTABLE_FORMAT_BIT;
    ic.imageType = VK_IMAGE_TYPE_2D;
    ic.format = imageFormat;
    ic.extent = {w, h, 1};
    ic.mipLevels = ic.arrayLayers = 1;
    ic.samples = VK_SAMPLE_COUNT_1_BIT;
    ic.tiling = VK_IMAGE_TILING_OPTIMAL;
    ic.usage = VK_IMAGE_USAGE_STORAGE_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT |
               VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT;
    VkImage image;
    CHECK(vkCreateImage(dev, &ic, nullptr, &image));
    VkMemoryRequirements req;
    vkGetImageMemoryRequirements(dev, image, &req);
    auto memory = allocate(req, 0);
    CHECK(vkBindImageMemory(dev, image, memory, 0));
    VkImageViewCreateInfo vc{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
    vc.image = image;
    vc.viewType = VK_IMAGE_VIEW_TYPE_2D;
    vc.format = viewFormat;
    vc.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
    VkImageView view;
    CHECK(vkCreateImageView(dev, &vc, nullptr, &view));
    constexpr auto general = VK_IMAGE_LAYOUT_GENERAL;
    VkDescriptorImageInfo info{VK_NULL_HANDLE, view, general};
    VkWriteDescriptorSet write{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
    write.dstSet = sets[2];
    write.descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_IMAGE;
    write.descriptorCount = 1;
    write.pImageInfo = &info;
    vkUpdateDescriptorSets(dev, 1, &write, 0, nullptr);

    memset(data[0], 0xff, capacity);
    memset(data[2], 0x55, capacity);
    CHECK(vkResetCommandPool(dev, commands, 0));
    VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    CHECK(vkBeginCommandBuffer(cmd, &begin));
    auto sync = [&](VkPipelineStageFlags src, VkAccessFlags from,
                    VkPipelineStageFlags dst, VkAccessFlags to) {
      VkImageMemoryBarrier b{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
      b.srcAccessMask = from;
      b.dstAccessMask = to;
      b.oldLayout = from ? general : VK_IMAGE_LAYOUT_UNDEFINED;
      b.newLayout = general;
      b.srcQueueFamilyIndex = b.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
      b.image = image;
      b.subresourceRange = vc.subresourceRange;
      vkCmdPipelineBarrier(cmd, src, dst, 0, 0, nullptr, 0, nullptr, 1, &b);
    };
    constexpr auto transfer = VK_PIPELINE_STAGE_TRANSFER_BIT;
    constexpr auto shader = VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT;
    sync(VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, 0, transfer, VK_ACCESS_TRANSFER_WRITE_BIT);
    VkClearColorValue zero{};
    vkCmdClearColorImage(cmd, image, general, &zero, 1, &vc.subresourceRange);
    sync(transfer, VK_ACCESS_TRANSFER_WRITE_BIT, shader, VK_ACCESS_SHADER_WRITE_BIT);
    auto dispatch = [&](VkPipeline p, VkPipelineLayout pl, VkDescriptorSet dst) {
      VkDescriptorSet pair[] = {dst, sets[1]};
      vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, p);
      vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pl, 0, 2, pair, 0, nullptr);
      vkCmdPushConstants(cmd, pl, compute, 0, sizeof(c), &c);
      vkCmdDispatch(cmd, (w + groupWidth - 1) / groupWidth, (h + 31) / 32, 1);
    };
    dispatch(generic, layout, sets[0]);
    dispatch(directPipeline, imageLayout, sets[2]);
    sync(shader | transfer, VK_ACCESS_SHADER_WRITE_BIT | VK_ACCESS_TRANSFER_WRITE_BIT,
         transfer, VK_ACCESS_TRANSFER_READ_BIT);
    VkBufferImageCopy copy{};
    copy.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1};
    copy.imageExtent = ic.extent;
    vkCmdCopyImageToBuffer(cmd, image, general, buffers[2], 1, &copy);
    VkMemoryBarrier host{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    host.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT | VK_ACCESS_TRANSFER_WRITE_BIT;
    host.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
    vkCmdPipelineBarrier(cmd, shader | transfer, VK_PIPELINE_STAGE_HOST_BIT,
                         0, 1, &host, 0, nullptr, 0, nullptr);
    CHECK(vkEndCommandBuffer(cmd));
    VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    submit.commandBufferCount = 1;
    submit.pCommandBuffers = &cmd;
    CHECK(vkQueueSubmit(queue, 1, &submit, VK_NULL_HANDLE));
    CHECK(vkQueueWaitIdle(queue));

    unsigned mismatches = 0;
    bool varied = false;
    for (unsigned i = 0; i < w * h; ++i) {
      auto a = data[0] + i * pixelBytes;
      auto b = data[2] + i * pixelBytes;
      varied |= memcmp(a, data[0], pixelBytes) != 0;
      if (memcmp(a, b, pixelBytes) && ++mismatches == 1) {
        fprintf(stderr, "%ux%u first mismatch (%u,%u) generic=", w, h, i % w, i / w);
        for (unsigned j = 0; j < pixelBytes; ++j) fprintf(stderr, "%02x", a[j]);
        fprintf(stderr, " direct=");
        for (unsigned j = 0; j < pixelBytes; ++j) fprintf(stderr, "%02x", b[j]);
        fprintf(stderr, "\n");
      }
    }
    for (unsigned i = w * h * pixelBytes; i < capacity; ++i)
      if (data[0][i] != 0xff || data[2][i] != 0x55) {
        fprintf(stderr, "FAIL %ux%u guard byte %u\n", w, h, i);
        return false;
      }
    if (!varied || mismatches) {
      fprintf(stderr, "FAIL %ux%u mismatched pixels=%u uniform reference=%d\n",
              w, h, mismatches, !varied);
      return false;
    }
    printf("PASS %ux%u (%u RGBA%u pixels)\n", w, h, w * h, pixelBytes * 2);
    return true;
  };
  bool ok = test(1200, 704);
#ifndef HARBOUR_VERIFY64
  ok &= test(600, 352);
#ifdef HARBOUR_VERIFY_DISPLAY
  directPipeline = pipeline(imageLayout, harbour_display32);
  ok &= test(1280, 720, 145);
#endif
#endif
  return ok ? 0 : 1;
}
