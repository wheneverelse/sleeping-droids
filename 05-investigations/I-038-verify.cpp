// Standalone synthetic comparison. All Vulkan objects live until process exit.
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <algorithm>
#include <iterator>
#ifdef HARBOUR_VERIFY_DEPTH
#include <cmath>
#include "resolve_fast_32bpp_1x2xmsaa_cs.h"
constexpr auto& reference = resolve_fast_32bpp_1x2xmsaa_cs;
#ifdef HARBOUR_VERIFY_D24
constexpr auto imageFormat = VK_FORMAT_D24_UNORM_S8_UINT;
#else
constexpr auto imageFormat = VK_FORMAT_D32_SFLOAT_S8_UINT;
#endif
constexpr uint32_t pixelBytes = 4, groupWidth = 64;
#if defined(HARBOUR_VERIFY_600)
constexpr uint32_t sourceInfo = 8 | (1 << 12);
#elif defined(HARBOUR_VERIFY_352) || defined(HARBOUR_VERIFY_704)
constexpr uint32_t sourceInfo = 15 | (1 << 12);
#else
constexpr uint32_t sourceInfo = 12 | (1 << 12);
#endif
constexpr uint32_t destInfo = 2 | (22 << 7);
#elif defined(HARBOUR_VERIFY_RGBA8)  // I-039
#include "resolve_fast_32bpp_1x2xmsaa_cs.h"
constexpr auto& reference = resolve_fast_32bpp_1x2xmsaa_cs;
constexpr auto imageFormat = VK_FORMAT_R8G8B8A8_UNORM;
constexpr uint32_t pixelBytes = 4, groupWidth = 64;
#if defined(HARBOUR_DISPLAY_WRITE)
constexpr uint32_t sourceInfo = 16;
#elif defined(HARBOUR_VERIFY_600)
constexpr uint32_t sourceInfo = 8;
#else
constexpr uint32_t sourceInfo = 15;  // Pitch 15, format 0.
#endif
#ifdef HARBOUR_DISPLAY_WRITE
constexpr uint32_t destInfo = (6 << 7) | (1 << 24);
#else
constexpr uint32_t destInfo = 2 | (6 << 7) | (1 << 24);  // Endian 2, RGBA8, swap.
#endif
#else  // I-038
#include "resolve_full_64bpp_cs.h"
constexpr auto& reference = resolve_full_64bpp_cs;
constexpr auto imageFormat = VK_FORMAT_R16G16B16A16_SFLOAT;
constexpr uint32_t pixelBytes = 8, groupWidth = 32;
constexpr uint32_t sourceInfo = 15 | (3u << 24);  // Pitch 15, 7e3 RGB + A2.
constexpr uint32_t destInfo = 1 | (26 << 7) | (2 << 13) | ((-5u & 63) << 16);
#endif

#define CHECK(call) do { VkResult r = (call); if (r != VK_SUCCESS) { \
  fprintf(stderr, "%s failed (%d)\n", #call, r); exit(1); } } while (0)

constexpr auto compute = VK_SHADER_STAGE_COMPUTE_BIT;
constexpr auto storage = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;

#if defined(HARBOUR_DISPLAY_WRITE)
constexpr uint32_t w = 1280, h = 720, pitch = 1280;
#elif defined(HARBOUR_VERIFY_600)
constexpr uint32_t w = 600, h = 352, pitch = 608;
#elif defined(HARBOUR_VERIFY_DEPTH) && !defined(HARBOUR_VERIFY_352) && !defined(HARBOUR_VERIFY_704)
constexpr uint32_t w = 960, h = 960, pitch = 960;
#elif defined(HARBOUR_VERIFY_352)
constexpr uint32_t w = 1200, h = 352, pitch = 1216;
#else
constexpr uint32_t w = 1200, h = 704, pitch = 1216;
#endif
constexpr uint32_t rows = (h + 31) & ~31u;
constexpr uint32_t guestBytes = pitch * rows * pixelBytes;
constexpr uint8_t sentinel = 0xa5;
static_assert(guestBytes == (w == 1280 ? 3768320 : w == 960 ? 3686400 : w == 600 ? 856064 : h == 352 ? 1712128 : pixelBytes == 4 ? 3424256 : 6848512));
// draw.h ResolveCopyShaderConstants. Zero offsets, bases, MSAA, sample and array.
constexpr uint32_t push[] = {
    sourceInfo,
    ((w / 8) << 5) | (1 << 16) | (1 << 19),       // width, scale 1x1
    destInfo,
    (pitch / 32) | ((rows / 32) << 10), 0};
static_assert(sizeof(push) == 20);

#ifndef HARBOUR_VERIFY_RGBA8
// Mirror SpirvShaderTranslator::UnclampedFloat32To7e3, including denormals
// and ties to even. Inputs are finite binary16 values promoted to float.
static uint32_t rgb(float v) {
  v = std::clamp(v, 0.0f, 31.875f);
  if (v == 0) return 0;
  uint32_t bits;
  memcpy(&bits, &v, 4);
  uint32_t biased = bits < 0x3e800000u
      ? ((bits & 0x7fffffu) | 0x800000u) >> std::min(125u - (bits >> 23), 24u)
      : bits - (124u << 23);
  return (biased + 0x7fff + ((biased >> 16) & 1)) >> 16;
}
#endif

static void seed(uint8_t* edram, uint8_t* upload) {
  memset(edram, 0, 10 << 20);
  uint32_t state = 38;
  for (uint32_t y = 0; y < h; ++y) {
    for (uint32_t x = 0; x < w; ++x) {
      uint32_t i = y * w + x;
#ifdef HARBOUR_VERIFY_DEPTH
      state = state * 1664525u + 1013904223u;
      uint32_t z = i < 256 ? (i & 1 ? 0xffffffu : 0u) : state >> 8;
      uint8_t stencil = i & 255;
      float depth = float(z) / 16777215.0f;
      if (imageFormat == VK_FORMAT_D32_SFLOAT_S8_UINT && i >= 256 && i < 65536)
        depth = (float(i) + 0.5f) / 16777215.0f;
      uint32_t packed = (uint32_t(std::nearbyint(depth * 16777215.0f)) << 8) | stencil;
      if (packed == 0xa5a5a5a5u) { packed ^= 1; stencil ^= 1; }
      if (imageFormat == VK_FORMAT_D32_SFLOAT_S8_UINT)
        memcpy(upload + 4*i, &depth, 4);
      else
        memcpy(upload + 4*i, &z, 4);
      upload[4*w*h+i] = stencil;
#elif defined(HARBOUR_VERIFY_RGBA8)
      // Sweep every byte per channel, then use independent pseudo-random bytes.
      uint32_t packed = 0;
      for (unsigned c = 0; c < 4; ++c) {
        state = state * 1664525u + 1013904223u;
        uint8_t value = i < 256 ? i * (17 + 2 * c) + 61 * c : state >> 24;
        packed |= uint32_t(value) << (8 * c);
      }
      // Swap and endian are permutations, so this guarantees a detectable write.
      if (packed == 0xa5a5a5a5u) packed ^= 1;
      memcpy(upload + pixelBytes * i, &packed, 4);
#else
      float rgba[4];
      for (unsigned c = 0; c < 4; ++c) {
        // Sweep every finite half per channel, then mix spatially varied
        // samples around the RGB and alpha quantization thresholds.
        state = state * 1664525u + 1013904223u;
        uint16_t bits = i * (40503u + 2 * c) + c * 9731u;
        if (i >= 65536) bits = 0x1000 + ((state >> 16) % (c == 3 ? 0x3000 : 0x4000));
        if ((bits & 0x7c00) == 0x7c00) bits = (bits & 0x8000) | 0x7bff;
        __fp16 half;
        memcpy(&half, &bits, 2);
        rgba[c] = half;
        memcpy(upload + 8 * i + 2 * c, &bits, 2);
      }
      uint32_t a = uint32_t(std::clamp(rgba[3], 0.0f, 1.0f) * 3.0f + 0.5f);
      uint32_t packed = rgb(rgba[0]) | (rgb(rgba[1]) << 10) | (rgb(rgba[2]) << 20) | (a << 30);
#endif
      uint32_t tile = (y / 16) * ((w + 79) / 80) + x / 80;
      unsigned column = x % 80;
#ifdef HARBOUR_VERIFY_DEPTH
      column = (column + 40) % 80;
#endif
      memcpy(edram + 4 * (tile * 1280 + (y % 16) * 80 + column), &packed, 4);
    }
  }
}

// GetTiledOffset2D for the selected texel size. Padding is interleaved.
static uint32_t offset(uint32_t x, uint32_t y) {
  uint32_t macro = ((x >> 5) + (y >> 5) * (pitch >> 5)) * (128 * pixelBytes);
  uint32_t micro = ((x & 7) + ((y & 14) << 2)) * pixelBytes;
  uint32_t t = macro + ((micro & ~15u) << 1) + (micro & 15) + ((y & 1) << 4);
  return ((t & ~511u) << 3) + ((y & 16) << 7) + ((t & 448) << 2) +
         (((((y & 8) >> 2) + (x >> 3)) & 3) << 6) + (t & 63);
}

static int compare(const uint8_t* original, const uint8_t* candidate) {
  unsigned different = 0, padding = 0, skipped = 0;
  for (unsigned y = 0; y < rows; ++y) {
    for (unsigned x = 0; x < pitch; ++x) {
      unsigned pos = offset(x, y);
      bool untouched = true;
      for (unsigned j = pos; j < pos + pixelBytes; ++j) {
        unsigned a = original[j], b = candidate[j];
        untouched &= a == sentinel;
        bool dirty = (x >= w || y >= h) && (a != sentinel || b != sentinel);
        if ((a != b || dirty) && !different && !padding)
          fprintf(stderr, "First failure (%u,%u) byte %u original=%02x candidate=%02x\n",
                  x, y, j, a, b);
        different += a != b;
        padding += dirty;
      }
      skipped += x < w && y < h && untouched;
    }
  }
  bool ok = !different && !padding && !skipped;
  printf("%s %u bytes, %u different, %u dirty padding bytes, %u untouched reference pixels\n",
         ok ? "PASS" : "FAIL", guestBytes, different, padding, skipped);
  return ok ? 0 : 1;
}

int main(int argc, char** argv) {
  if (argc != 2) return fprintf(stderr, "Usage: verify candidate.spv\n"), 1;
  FILE* file = fopen(argv[1], "rb");
  if (!file) return perror(argv[1]), 1;
  if (fseek(file, 0, SEEK_END)) return perror("fseek"), 1;
  long length = ftell(file);
  if (length < 20 || length % 4) return fprintf(stderr, "Invalid SPIR-V size\n"), 1;
  rewind(file);
  std::vector<uint32_t> code(length / 4);
  if (fread(code.data(), 4, code.size(), file) != code.size() || code[0] != 0x07230203)
    return fprintf(stderr, "Invalid SPIR-V file\n"), 1;
  fclose(file);

  VkInstance instance;
  VkInstanceCreateInfo instanceInfo{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
  CHECK(vkCreateInstance(&instanceInfo, nullptr, &instance));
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
  VkDescriptorSetLayout layouts[4];
  CHECK(vkCreateDescriptorSetLayout(dev, &lc, nullptr, layouts));

  layouts[3] = layouts[1] = layouts[0];
  binding.descriptorType = VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE;
#ifdef HARBOUR_VERIFY_DEPTH
  VkDescriptorSetLayoutBinding aspects[] = {binding, binding};
  aspects[1].binding = 1;
  lc.bindingCount = 2;
  lc.pBindings = aspects;
#endif
  CHECK(vkCreateDescriptorSetLayout(dev, &lc, nullptr, &layouts[2]));
  VkDescriptorSetLayout direct[] = {layouts[2], layouts[1]};
  VkPushConstantRange range{compute, 0, sizeof(push)};
  VkPipelineLayoutCreateInfo pc{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
  pc.setLayoutCount = 2;
  pc.pSetLayouts = layouts;
  pc.pushConstantRangeCount = 1;
  pc.pPushConstantRanges = &range;
  VkPipelineLayout layout;
  CHECK(vkCreatePipelineLayout(dev, &pc, nullptr, &layout));

  VkPipelineLayout imageLayout;
  pc.pSetLayouts = direct;
  pc.pushConstantRangeCount = 0;
  CHECK(vkCreatePipelineLayout(dev, &pc, nullptr, &imageLayout));

  VkDescriptorPoolSize counts[] = {{storage, 3}, {VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE, 2}};
  VkDescriptorPoolCreateInfo poolInfo{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
  poolInfo.maxSets = 4;
  poolInfo.poolSizeCount = 2;
  poolInfo.pPoolSizes = counts;
  VkDescriptorPool pool;
  CHECK(vkCreateDescriptorPool(dev, &poolInfo, nullptr, &pool));
  VkDescriptorSetAllocateInfo alloc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
  alloc.descriptorPool = pool;
  alloc.descriptorSetCount = 4;
  alloc.pSetLayouts = layouts;
  VkDescriptorSet sets[4];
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
  uint8_t* data[4];
  VkBuffer buffers[4];
  const uint32_t sizes[] = {10 << 20, guestBytes, w * h * (pixelBytes + 1), guestBytes};
  for (unsigned i = 0; i < 4; ++i) {
    auto capacity = sizes[i];
    VkBufferCreateInfo bc{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    bc.size = capacity;
    bc.usage = i == 2 ? VK_BUFFER_USAGE_TRANSFER_SRC_BIT : VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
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
  seed(data[0], data[2]);
  memset(data[1], sentinel, guestBytes);
  memset(data[3], sentinel, guestBytes);

  VkCommandPoolCreateInfo cc{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
  cc.queueFamilyIndex = family;
  VkCommandPool commands;
  CHECK(vkCreateCommandPool(dev, &cc, nullptr, &commands));
  VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
  ca.commandPool = commands;
  ca.commandBufferCount = 1;
  VkCommandBuffer cmd;
  CHECK(vkAllocateCommandBuffers(dev, &ca, &cmd));
  auto pipeline = [&](VkPipelineLayout layout, const auto& words) {
    VkShaderModuleCreateInfo sc{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
    sc.pCode = std::data(words);
    sc.codeSize = std::size(words) * 4;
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
  auto original = pipeline(layout, reference);
  auto candidate = pipeline(imageLayout, code);

  VkImageCreateInfo ic{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
  ic.imageType = VK_IMAGE_TYPE_2D;
  ic.format = imageFormat;
  ic.extent = {w, h, 1};
  ic.mipLevels = ic.arrayLayers = 1;
  ic.samples = VK_SAMPLE_COUNT_1_BIT;
  ic.tiling = VK_IMAGE_TILING_OPTIMAL;
  ic.usage = VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT;
  VkImage image;
  CHECK(vkCreateImage(dev, &ic, nullptr, &image));
  VkMemoryRequirements req;
  vkGetImageMemoryRequirements(dev, image, &req);
  auto memory = allocate(req, 0);
  CHECK(vkBindImageMemory(dev, image, memory, 0));
  VkImageViewCreateInfo vc{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
  vc.image = image;
  vc.viewType = VK_IMAGE_VIEW_TYPE_2D;
  vc.format = ic.format;
  vc.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
#ifdef HARBOUR_VERIFY_DEPTH
  vc.subresourceRange.aspectMask = VK_IMAGE_ASPECT_DEPTH_BIT;
#endif
  VkImageView view;
  CHECK(vkCreateImageView(dev, &vc, nullptr, &view));
  constexpr auto sampled = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL;
  VkDescriptorImageInfo info{VK_NULL_HANDLE, view, sampled};
  VkWriteDescriptorSet write{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
  write.dstSet = sets[2];
  write.descriptorType = VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE;
  write.descriptorCount = 1;
  write.pImageInfo = &info;
  vkUpdateDescriptorSets(dev, 1, &write, 0, nullptr);

#ifdef HARBOUR_VERIFY_DEPTH
  vc.subresourceRange.aspectMask = VK_IMAGE_ASPECT_STENCIL_BIT;
  CHECK(vkCreateImageView(dev, &vc, nullptr, &info.imageView));
  write.dstBinding = 1;
  vkUpdateDescriptorSets(dev, 1, &write, 0, nullptr);
  vc.subresourceRange.aspectMask |= VK_IMAGE_ASPECT_DEPTH_BIT;
#endif
  VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
  CHECK(vkBeginCommandBuffer(cmd, &begin));
  constexpr auto transfer = VK_PIPELINE_STAGE_TRANSFER_BIT;
  constexpr auto shader = VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT;
  VkImageMemoryBarrier barrier{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
  barrier.srcQueueFamilyIndex = barrier.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
  barrier.image = image;
  barrier.subresourceRange = vc.subresourceRange;
  barrier.oldLayout = VK_IMAGE_LAYOUT_UNDEFINED;
  barrier.newLayout = VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;
  barrier.dstAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
  vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, transfer,
                       0, 0, nullptr, 0, nullptr, 1, &barrier);
  VkBufferImageCopy copy{};
  copy.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1};
  copy.imageExtent = ic.extent;
#ifdef HARBOUR_VERIFY_DEPTH
  copy.imageSubresource.aspectMask = VK_IMAGE_ASPECT_DEPTH_BIT;
  vkCmdCopyBufferToImage(cmd, buffers[2], image, barrier.newLayout, 1, &copy);
  copy.bufferOffset = w*h*4;
  copy.imageSubresource.aspectMask = VK_IMAGE_ASPECT_STENCIL_BIT;
#endif
  vkCmdCopyBufferToImage(cmd, buffers[2], image, barrier.newLayout, 1, &copy);
  barrier.oldLayout = barrier.newLayout;
  barrier.newLayout = sampled;
  barrier.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
  barrier.dstAccessMask = VK_ACCESS_SHADER_READ_BIT;
  vkCmdPipelineBarrier(cmd, transfer, shader, 0, 0, nullptr, 0, nullptr, 1, &barrier);

  constexpr auto point = VK_PIPELINE_BIND_POINT_COMPUTE;
  vkCmdBindPipeline(cmd, point, original);
  vkCmdBindDescriptorSets(cmd, point, layout, 0, 2, sets, 0, nullptr);
  vkCmdPushConstants(cmd, layout, compute, 0, sizeof(push), push);
  // draw.cpp uses 8 pixels per thread for Fast32 and 4 for Full64.
  vkCmdDispatch(cmd, (w + groupWidth - 1) / groupWidth, h / 8, 1);
  vkCmdBindPipeline(cmd, point, candidate);
  vkCmdBindDescriptorSets(cmd, point, imageLayout, 0, 2, sets + 2, 0, nullptr);
#ifdef HARBOUR_VERIFY_VECTOR
  static_assert(h % 32 == 0 && w % 8 == 0 && pixelBytes == 4);
  vkCmdDispatch(cmd, w / 8, h / 32, 1);
#else
  vkCmdDispatch(cmd, w / 8, h / 8, 1);
#endif

  VkMemoryBarrier host{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
  host.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT;
  host.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
  vkCmdPipelineBarrier(cmd, shader, VK_PIPELINE_STAGE_HOST_BIT,
                       0, 1, &host, 0, nullptr, 0, nullptr);
  CHECK(vkEndCommandBuffer(cmd));
  VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
  submit.commandBufferCount = 1;
  submit.pCommandBuffers = &cmd;
  CHECK(vkQueueSubmit(queue, 1, &submit, VK_NULL_HANDLE));
  CHECK(vkQueueWaitIdle(queue));
  return compare(data[1], data[3]);
}
