// Device-only, synthetic input. Run once per extent with the Android Vulkan loader.
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include "texture_load_depth_unorm_cs.h"
#include "harbour_direct_depth.h"
#define VK_CHECK(call) do { VkResult r = (call); if (r != VK_SUCCESS) { \
  fprintf(stderr, "%s failed (%d)\n", #call, int(r)); return 2; } } while (0)

int main(int argc, char** argv) {
  if (argc != 3) return 1;
  unsigned w = atoi(argv[1]), h = atoi(argv[2]);
  if (!w || !h || w > 1200 || h > 960 || (w % 8)) return 1;
  VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
  VkInstance instance;
  VK_CHECK(vkCreateInstance(&ci,nullptr,&instance));
  uint32_t n=1;
  VkPhysicalDevice gpu;
  VK_CHECK(vkEnumeratePhysicalDevices(instance,&n,&gpu));
  if (!n) return 2;
  VkPhysicalDeviceProperties props;
  vkGetPhysicalDeviceProperties(gpu,&props);
  VkPhysicalDeviceMemoryProperties mp;
  vkGetPhysicalDeviceMemoryProperties(gpu,&mp);
  vkGetPhysicalDeviceQueueFamilyProperties(gpu,&n,nullptr);
  if (!n || n>64) return 2;
  VkQueueFamilyProperties families[64];
  vkGetPhysicalDeviceQueueFamilyProperties(gpu,&n,families);
  unsigned family=0;
  while (family<n && !(families[family].queueFlags & VK_QUEUE_COMPUTE_BIT)) ++family;
  if (family==n) return 2;
  float priority=1;
  VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
  qi.queueFamilyIndex=family; qi.queueCount=1; qi.pQueuePriorities=&priority;
  VkDeviceCreateInfo di{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
  di.queueCreateInfoCount=1; di.pQueueCreateInfos=&qi;
  VkDevice device;
  VK_CHECK(vkCreateDevice(gpu,&di,nullptr,&device));
  VkQueue queue;
  vkGetDeviceQueue(device,family,0,&queue);
  auto alloc=[&](VkMemoryRequirements req, unsigned need, VkDeviceMemory* out) {
    for(unsigned i=0;i<mp.memoryTypeCount;++i) {
      if (!(req.memoryTypeBits&(1u<<i)) || (mp.memoryTypes[i].propertyFlags&need)!=need) continue;
      VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
      ai.memoryTypeIndex=i; ai.allocationSize=req.size;
      return vkAllocateMemory(device,&ai,nullptr,out);
    }
    return VK_ERROR_FEATURE_NOT_PRESENT;
  };
  VkBuffer bufs[3];
  VkDeviceMemory mem[4];
  void* ptr[3];
  VkMemoryRequirements req;
  const unsigned pitch=(w+31)&~31u;
  const unsigned sizes[]={pitch*((h+31)&~31u)*4+65536,w*h*4,w*h*4};
  for(unsigned i=0;i<3;++i) {
    VkBufferCreateInfo b{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    b.size=sizes[i]; b.usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT;
    VK_CHECK(vkCreateBuffer(device,&b,nullptr,&bufs[i]));
    vkGetBufferMemoryRequirements(device,bufs[i],&req);
    VK_CHECK(alloc(req,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,&mem[i]));
    VK_CHECK(vkBindBufferMemory(device,bufs[i],mem[i],0));
    VK_CHECK(vkMapMemory(device,mem[i],0,sizes[i],0,&ptr[i]));
    memset(ptr[i],0x40+i,sizes[i]);
  }
  auto* src=static_cast<uint32_t*>(ptr[0]);
  for(unsigned i=0;i<sizes[0]/4;++i)
    src[i]=i%31==0 ? 0u : i%31==1 ? UINT32_MAX : i*2654435761u;
  VkImageCreateInfo image{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
  image.flags=VK_IMAGE_CREATE_MUTABLE_FORMAT_BIT;
  image.imageType=VK_IMAGE_TYPE_2D; image.format=VK_FORMAT_R32_SFLOAT;
  image.extent={w,h,1}; image.mipLevels=image.arrayLayers=1; image.samples=VK_SAMPLE_COUNT_1_BIT;
  image.usage=VK_IMAGE_USAGE_STORAGE_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_SAMPLED_BIT;
  VkImage output;
  VK_CHECK(vkCreateImage(device,&image,nullptr,&output));
  vkGetImageMemoryRequirements(device,output,&req);
  VK_CHECK(alloc(req,0,&mem[3]));
  VK_CHECK(vkBindImageMemory(device,output,mem[3],0));
  VkImageViewCreateInfo vi{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
  vi.image=output; vi.viewType=VK_IMAGE_VIEW_TYPE_2D; vi.format=VK_FORMAT_R32_UINT;
  vi.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
  VkImageView view;
  VK_CHECK(vkCreateImageView(device,&vi,nullptr,&view));
  VkDescriptorPoolSize ps[]={{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,2},{VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,1}};
  VkDescriptorPoolCreateInfo pc{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
  pc.poolSizeCount=2; pc.pPoolSizes=ps; pc.maxSets=3;
  VkDescriptorPool pool;
  VK_CHECK(vkCreateDescriptorPool(device,&pc,nullptr,&pool));
  VkDescriptorSetLayout layouts[3];
  VkDescriptorSet sets[3];
  for(unsigned i=0;i<3;++i) {
    VkDescriptorSetLayoutBinding binding{0,ps[i==2].type,1,VK_SHADER_STAGE_COMPUTE_BIT,nullptr};
    VkDescriptorSetLayoutCreateInfo li{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
    li.bindingCount=1; li.pBindings=&binding;
    VK_CHECK(vkCreateDescriptorSetLayout(device,&li,nullptr,&layouts[i]));
    VkDescriptorSetAllocateInfo ai{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
    ai.descriptorPool=pool; ai.descriptorSetCount=1; ai.pSetLayouts=&layouts[i];
    VK_CHECK(vkAllocateDescriptorSets(device,&ai,&sets[i]));
    VkDescriptorBufferInfo bi{bufs[i],0,sizes[i]};
    VkDescriptorImageInfo ii{VK_NULL_HANDLE,view,VK_IMAGE_LAYOUT_GENERAL};
    VkWriteDescriptorSet wr{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
    wr.dstSet=sets[i]; wr.descriptorCount=1; wr.descriptorType=binding.descriptorType;
    wr.pBufferInfo=&bi; wr.pImageInfo=&ii;
    vkUpdateDescriptorSets(device,1,&wr,0,nullptr);
  }
  VkCommandPoolCreateInfo cp{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
  cp.queueFamilyIndex=family;
  VkCommandPool cmds;
  VK_CHECK(vkCreateCommandPool(device,&cp,nullptr,&cmds));
  VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
  ca.commandPool=cmds; ca.commandBufferCount=1;
  VkCommandBuffer cmd;
  VK_CHECK(vkAllocateCommandBuffers(device,&ca,&cmd));
  VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
  VK_CHECK(vkBeginCommandBuffer(cmd,&begin));
  VkImageMemoryBarrier barrier{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
  barrier.srcQueueFamilyIndex=barrier.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;
  barrier.image=output; barrier.subresourceRange=vi.subresourceRange;
  barrier.newLayout=VK_IMAGE_LAYOUT_GENERAL; barrier.dstAccessMask=VK_ACCESS_SHADER_WRITE_BIT;
  vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,0,
                       0,nullptr,0,nullptr,1,&barrier);
  VkPipelineLayout pl[2];
  VkPipeline pipelines[2];
  for(unsigned i=0;i<2;++i) {
    VkShaderModuleCreateInfo module{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
    module.pCode=i ? harbour_direct_depth : texture_load_depth_unorm_cs;
    module.codeSize=i ? sizeof(harbour_direct_depth) : sizeof(texture_load_depth_unorm_cs);
    VkShaderModule shader;
    VK_CHECK(vkCreateShaderModule(device,&module,nullptr,&shader));
    VkDescriptorSetLayout pair[]={layouts[i+1],layouts[0]};
    VkDescriptorSet use[]={sets[i+1],sets[0]};
    uint32_t constants[]={153,0,pitch,(h+31)&~31u,w,h,1,0,w*4,h};
    VkPushConstantRange range{VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(constants)};
    VkPipelineLayoutCreateInfo layout{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    layout.setLayoutCount=2; layout.pSetLayouts=pair;
    layout.pushConstantRangeCount=1; layout.pPushConstantRanges=&range;
    VK_CHECK(vkCreatePipelineLayout(device,&layout,nullptr,&pl[i]));
    VkComputePipelineCreateInfo pi{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
    pi.layout=pl[i]; pi.stage.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
    pi.stage.module=shader; pi.stage.pName="main"; pi.stage.stage=VK_SHADER_STAGE_COMPUTE_BIT;
    VK_CHECK(vkCreateComputePipelines(device,VK_NULL_HANDLE,1,&pi,nullptr,&pipelines[i]));
    vkDestroyShaderModule(device,shader,nullptr);
    vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipelines[i]);
    vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pl[i],0,2,use,0,nullptr);
    vkCmdPushConstants(cmd,pl[i],VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(constants),constants);
    vkCmdDispatch(cmd,(w+31)/32,(h+31)/32,1);
  }
  barrier.oldLayout=VK_IMAGE_LAYOUT_GENERAL; barrier.newLayout=VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;
  barrier.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT; barrier.dstAccessMask=VK_ACCESS_TRANSFER_READ_BIT;
  vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,
                       0,nullptr,0,nullptr,1,&barrier);
  VkBufferImageCopy copy{};
  copy.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1}; copy.imageExtent=image.extent;
  vkCmdCopyImageToBuffer(cmd,output,barrier.newLayout,bufs[2],1,&copy);
  VkMemoryBarrier host{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
  host.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT|VK_ACCESS_TRANSFER_WRITE_BIT;
  host.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
  vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,
                       1,&host,0,nullptr,0,nullptr);
  VK_CHECK(vkEndCommandBuffer(cmd));
  VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO}; si.commandBufferCount=1; si.pCommandBuffers=&cmd;
  VK_CHECK(vkQueueSubmit(queue,1,&si,VK_NULL_HANDLE));
  VK_CHECK(vkQueueWaitIdle(queue));
  unsigned bad=0;
  for(unsigned i=0;i<w*h;++i)
    bad+=static_cast<uint32_t*>(ptr[1])[i]!=static_cast<uint32_t*>(ptr[2])[i];
  printf("%s %ux%u mismatches=%u/%u\n",props.deviceName,w,h,bad,w*h);
  vkDestroyCommandPool(device,cmds,nullptr);
  vkDestroyDescriptorPool(device,pool,nullptr);
  for(unsigned i=0;i<2;++i) {
    vkDestroyPipeline(device,pipelines[i],nullptr);
    vkDestroyPipelineLayout(device,pl[i],nullptr);
  }
  vkDestroyImageView(device,view,nullptr);
  vkDestroyImage(device,output,nullptr);
  for(unsigned i=0;i<3;++i) {
    vkDestroyDescriptorSetLayout(device,layouts[i],nullptr);
    vkUnmapMemory(device,mem[i]);
    vkDestroyBuffer(device,bufs[i],nullptr);
    vkFreeMemory(device,mem[i],nullptr);
  }
  vkFreeMemory(device,mem[3],nullptr);
  vkDestroyDevice(device,nullptr);
  vkDestroyInstance(instance,nullptr);
  return bad!=0;
}
