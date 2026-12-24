// Included inside DeferredCommandBuffer for the packet audit and opt-in merge trial.
size_t packet_previous_=SIZE_MAX, packet_current_=SIZE_MAX, packet_used_=SIZE_MAX;
public:
unsigned InspectVertexPacket(VkBuffer shared, uint64_t bytes
#ifdef HARBOUR_MERGE_STREAM
    , bool* merged=nullptr, uint64_t expected_dst=0, uint32_t expected_count=0
#endif
    ) {
#ifdef HARBOUR_MERGE_STREAM
  size_t end_draw=0, transfer=0;
  bool eligible=merged!=nullptr;
  if(merged)*merged=false;
#endif
  using C=Command;
  const auto* stream=command_stream_.data();
  const size_t a=packet_previous_, b=packet_current_;
  if(a>=b || b>=command_stream_.size())return 1;
  auto header=[&](size_t i)->const CommandHeader& {
    return *reinterpret_cast<const CommandHeader*>(stream+i);
  };
  auto args=[&](size_t i) {
    return reinterpret_cast<const uint8_t*>(stream+i+kCommandHeaderSizeElements);
  };
  auto length=[&](size_t i){return size_t(header(i).arguments_size_elements)*sizeof(uintmax_t);};
  if(header(a).command!=C::kVkBeginRendering || header(b).command!=C::kVkBeginRendering)return 1;
  if(length(a)!=length(b) || length(a)<sizeof(ArgsVkBeginRendering))return 2;
  const auto& x=*reinterpret_cast<const ArgsVkBeginRendering*>(args(a));
  const auto& y=*reinterpret_cast<const ArgsVkBeginRendering*>(args(b));
  if(x.flags || y.flags || x.layer_count!=y.layer_count || x.view_mask!=y.view_mask ||
     x.color_attachment_count!=y.color_attachment_count || x.color_attachment_count>8 ||
     x.has_depth_attachment!=y.has_depth_attachment || x.has_stencil_attachment!=y.has_stencil_attachment ||
     std::memcmp(&x.render_area,&y.render_area,sizeof(VkRect2D)))return 2;
  const unsigned n=x.color_attachment_count+x.has_depth_attachment+x.has_stencil_attachment;
  const size_t offset=rex::align(sizeof(x),alignof(VkRenderingAttachmentInfo));
  if(!n || offset+n*sizeof(VkRenderingAttachmentInfo)>length(a))return 2;
  for(unsigned j=0;j<n;++j) {
    auto& p=reinterpret_cast<const VkRenderingAttachmentInfo*>(args(a)+offset)[j];
    auto& q=reinterpret_cast<const VkRenderingAttachmentInfo*>(args(b)+offset)[j];
    if(p.pNext || q.pNext || p.imageView!=q.imageView || p.imageLayout!=q.imageLayout ||
       p.resolveMode || q.resolveMode)return 2;
    if(p.imageView && (p.loadOp!=VK_ATTACHMENT_LOAD_OP_LOAD || q.loadOp!=VK_ATTACHMENT_LOAD_OP_LOAD ||
        p.storeOp!=VK_ATTACHMENT_STORE_OP_STORE || q.storeOp!=VK_ATTACHMENT_STORE_OP_STORE))return 2;
  }
  unsigned state=0, draws=0;
  for(size_t i=a+kCommandHeaderSizeElements+header(a).arguments_size_elements;i<b;) {
    const auto& h=header(i);
    size_t next=i+kCommandHeaderSizeElements+h.arguments_size_elements;
    if(next>b)return 3;
    switch(h.command) {
      case C::kVkDraw: case C::kVkDrawIndexed:
        if(state || ++draws>1)return 3;
#ifdef HARBOUR_MERGE_STREAM
        if(h.command!=C::kVkDraw || length(i)<sizeof(ArgsVkDraw))eligible=false;
        else {
          auto& draw=*reinterpret_cast<const ArgsVkDraw*>(args(i));
          if(draw.vertex_count!=expected_count || draw.instance_count!=1 ||
             draw.first_vertex || draw.first_instance)eligible=false;
        }
#endif
        break;
      case C::kVkBindDescriptorSets: case C::kVkBindIndexBuffer: case C::kVkBindPipeline:
      case C::kVkPushConstants: case C::kVkSetBlendConstants: case C::kVkSetDepthBias:
      case C::kVkSetScissor: case C::kVkSetStencilCompareMask: case C::kVkSetStencilReference:
      case C::kVkSetStencilWriteMask: case C::kVkSetViewport:
        if(state)return 4;
        break;
      case C::kVkEndRendering:
        if(state || draws!=1)return 3;
#ifdef HARBOUR_MERGE_STREAM
        end_draw=i;
        transfer=next;
#endif
        state=1;
        break;
      case C::kVkPipelineBarrier: {
        if((state!=1 && state!=3) || length(i)<sizeof(ArgsVkPipelineBarrier))return 5;
        auto& r=*reinterpret_cast<const ArgsVkPipelineBarrier*>(args(i));
        size_t start=rex::align(sizeof(r),alignof(VkBufferMemoryBarrier));
        if(r.dependency_flags || r.memory_barrier_count || r.image_memory_barrier_count ||
           r.buffer_memory_barrier_count!=1 || start+sizeof(VkBufferMemoryBarrier)>length(i))return 5;
        auto& m=*reinterpret_cast<const VkBufferMemoryBarrier*>(args(i)+start);
        if(m.pNext || m.buffer!=shared || m.offset || m.size!=VK_WHOLE_SIZE ||
           m.srcQueueFamilyIndex!=VK_QUEUE_FAMILY_IGNORED ||
           m.dstQueueFamilyIndex!=VK_QUEUE_FAMILY_IGNORED)return 5;
        constexpr auto reads=VK_ACCESS_SHADER_READ_BIT|VK_ACCESS_INDEX_READ_BIT|VK_ACCESS_TRANSFER_READ_BIT;
        if(state==1 ? (m.srcAccessMask!=reads || m.dstAccessMask!=VK_ACCESS_TRANSFER_WRITE_BIT ||
                       r.dst_stage_mask!=VK_PIPELINE_STAGE_TRANSFER_BIT)
                    : (m.dstAccessMask!=reads || m.srcAccessMask!=VK_ACCESS_TRANSFER_WRITE_BIT ||
                       r.src_stage_mask!=VK_PIPELINE_STAGE_TRANSFER_BIT))return 5;
#ifdef HARBOUR_MERGE_STREAM
        const auto stages=state==1 ? r.src_stage_mask : r.dst_stage_mask;
        if(!(stages&VK_PIPELINE_STAGE_VERTEX_SHADER_BIT) ||
           !(stages&VK_PIPELINE_STAGE_VERTEX_INPUT_BIT) || m.pNext)eligible=false;
#endif
        ++state;
        break;
      }
      case C::kVkCopyBuffer: {
        size_t start=rex::align(sizeof(ArgsVkCopyBuffer),alignof(VkBufferCopy));
        if(state!=2 || length(i)<start+sizeof(VkBufferCopy))return 6;
        auto& r=*reinterpret_cast<const ArgsVkCopyBuffer*>(args(i));
        auto& region=*reinterpret_cast<const VkBufferCopy*>(args(i)+start);
        if(!r.src_buffer || r.src_buffer==shared || r.dst_buffer!=shared ||
           r.region_count!=1 || region.size!=bytes || !bytes)return 6;
#ifdef HARBOUR_MERGE_STREAM
        if(region.dstOffset!=expected_dst || (region.srcOffset|region.dstOffset|bytes)&3)eligible=false;
#endif
        state=3;
        break;
      }
      default:return 7;
    }
    i=next;
  }
  if(state!=4)return 5;
  if(a==packet_used_)return 8;
  packet_used_=b;
#ifdef HARBOUR_MERGE_STREAM
  // Original: begin A, draw, end A, transfer with both barriers, begin B.
  // Keep all state changes and move the complete transfer just before A.
  if(eligible && b+kCommandHeaderSizeElements+header(b).arguments_size_elements==command_stream_.size()
      && a<end_draw && end_draw<transfer && transfer<b) {
    auto first=command_stream_.begin();
    std::rotate(first+a,first+transfer,first+b);
    command_stream_.resize(end_draw+(b-transfer));
    packet_previous_=packet_current_=packet_used_=SIZE_MAX;
    *merged=true;
  }
#endif
  return 0;
}
private:
