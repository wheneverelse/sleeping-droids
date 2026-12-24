// Included in Slices. The interval after the last pass ends at submission end.
static constexpr unsigned stride=4, capacity=64, queries=limits+2*capacity;
static inline thread_local std::unordered_map<VkPipeline,uint64_t> shaders;
struct Gap {
  unsigned ordinal, mask, dispatches, buffers, images, barriers, clears;
  uint64_t groups;
#ifdef HARBOUR_TEXTURE
  harbour_texture::Load loads[4];
#endif
};
Gap gaps[capacity]{};
Gap* gap=nullptr;
unsigned used=0, phase=0, ordinal=0, area=0, buffers_before=0;
void bind(VkPipeline) {}
void observe(uint64_t) {}
void after(VkCommandBuffer, unsigned) {}
void before(VkCommandBuffer, unsigned tag, unsigned x, unsigned y, unsigned z) {
  unsigned kind=tag&255;
  dispatch(kind,x,y,z);
  if (!gap) return;
#ifdef HARBOUR_TEXTURE
  unsigned key=tag>>8;
  if (kind==4 && gap->dispatches<4 && key && key<=harbour_texture::pending.size())
    gap->loads[gap->dispatches]=harbour_texture::pending[key-1];
#endif
  gap->mask |= 1u<<kind;
  ++gap->dispatches;
  gap->groups += uint64_t(x)*y*z;
}
void end_pass(VkCommandBuffer cmd) {
  // finish_pass advances cuts immediately after this hook.
  if (cuts<limits && !(cuts==limits-1 && count.draws>=256*limits)) return;
  unsigned index=ordinal++;
  if (index%stride!=phase || used>=capacity) return;
  gap=&gaps[used];
  gap->ordinal=index;
  buffers_before=count.copies;
  stamp(cmd,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,pool,2+limits+2*used);
}
void close_gap(VkCommandBuffer cmd) {
  if (!gap) return;
  gap->buffers=count.copies-buffers_before;
  stamp(cmd,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,pool,3+limits+2*used);
  ++used;
  gap=nullptr;
}
void begin_pass(VkCommandBuffer cmd) { close_gap(cmd); }
void report_pairs(uint64_t serial,uint64_t mask,double period,
                  PFN_vkGetQueryPoolResults read,VkDevice device) const {
  uint64_t ticks[2*capacity];
  if (!used || read(device,pool,2+limits,2*used,sizeof(ticks),ticks,sizeof(uint64_t),
                   VK_QUERY_RESULT_64_BIT)!=VK_SUCCESS) return;
  char line[3800];
  size_t pos=std::snprintf(line,sizeof(line),"gaps9=%llu",(unsigned long long)serial);
  for(unsigned i=0;i<used;++i) {
    const auto& g=gaps[i];
#ifdef HARBOUR_TEXTURE
    if (g.mask==16 && g.groups>=800 && g.dispatches<=4) {
      char detail[768];
      size_t len=std::snprintf(detail,sizeof(detail),"tex9=%llu,%u",(unsigned long long)serial,g.ordinal);
      for (unsigned j=0;j<g.dispatches;++j) {
        const auto& t=g.loads[j];
        int n=std::snprintf(detail+len,sizeof(detail)-len,
            " %u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u",
            t.id,t.width,t.height,t.format,t.shader,t.tiled,t.endian,t.level,t.max_level,
            t.convert,t.groups,t.cause,t.resolve,t.age);
        if(n<=0 || size_t(n)>=sizeof(detail)-len)return;
        len+=size_t(n);
      }
      __android_log_write(ANDROID_LOG_ERROR,"HarbourGPU",detail);
    }
#endif
    int n=std::snprintf(line+pos,sizeof(line)-pos," %u,%u,%u,%llu,%u,%u,%u,%u,%llu",
        g.ordinal,g.mask,g.dispatches,(unsigned long long)g.groups,
        g.buffers,g.images,g.barriers,g.clears,
        (unsigned long long)(((ticks[2*i+1]-ticks[2*i])&mask)*period));
    if(n<=0 || size_t(n)>=sizeof(line)-pos) return;
    pos+=size_t(n);
  }
  __android_log_write(ANDROID_LOG_ERROR,"HarbourGPU",line);
}
