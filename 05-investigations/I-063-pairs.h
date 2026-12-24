// Included in Slices. Sample every sixteenth pass transition after the first pass.
static constexpr unsigned stride=16, capacity=96, queries=limits+3*capacity;
static inline thread_local std::unordered_map<VkPipeline,uint64_t> shaders;
static inline thread_local std::unordered_map<VkPipeline,unsigned> external;
#include "harbour_breaks.h"
struct Pair {
  uint64_t shader{};
  unsigned flags{}, draws{}, segment{}, kinds{};
  bool mixed{};
};
Pair pairs[capacity]{};
unsigned phase{}, used{}, ordinal{}, area{};
uint64_t bound{};
Pair* pending=nullptr;
Pair* current=nullptr;

void bind(VkPipeline pipeline) {
  auto it=shaders.find(pipeline);
  bound=external.count(pipeline) || it==shaders.end() ? 0 : it->second;
}
void before(VkCommandBuffer, unsigned tag, unsigned x, unsigned y, unsigned z) {
  unsigned kind=tag&255;
  dispatch(kind,x,y,z);
  breaks.mask|=4;
  if(pending)pending->kinds|=1u<<kind;
}
void after(VkCommandBuffer, unsigned) {}
void mark(VkCommandBuffer cmd,unsigned k) {
  stamp(cmd,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,pool,2+limits+3*used+k);
}
void begin_pass(VkCommandBuffer cmd) {
  if(!pending)return;
  current=pending;
  pending=nullptr;
  current->flags=breaks.mask | (breaks.same?32:0);
  current->segment=cuts+1;
  mark(cmd,1);
}
void observe(uint64_t) {
  if(!current)return;
  if(!current->draws)current->shader=bound;
  else if(current->shader!=bound)current->mixed=true;
  ++current->draws;
}
void end_pass(VkCommandBuffer cmd) {
  breaks.mask=0;
  if(current) {
    mark(cmd,2);
    ++used;
    current=nullptr;
  }
  if(ordinal++%stride!=phase || used>=capacity)return;
  pending=&pairs[used];
  mark(cmd,0);
}
void report_pairs(uint64_t serial,uint64_t mask,double period,
                  PFN_vkGetQueryPoolResults read,VkDevice device) const {
  uint64_t ticks[3*capacity];
  if(!used || read(device,pool,2+limits,3*used,sizeof(ticks),ticks,sizeof(uint64_t),
                   VK_QUERY_RESULT_64_BIT)!=VK_SUCCESS)return;
  for(unsigned start=0;start<used;start+=32) {
    char line[3000];
    size_t pos=std::snprintf(line,sizeof(line),"edges=%llu %u",(unsigned long long)serial,start);
    for(unsigned i=start;i<used && i<start+32;++i) {
      auto& p=pairs[i];
      auto* t=ticks+3*i;
      int n=std::snprintf(line+pos,sizeof(line)-pos," %u,%u,%u,%u,%llx,%u,%llu,%llu",
          p.segment,p.flags,p.kinds,p.draws,(unsigned long long)p.shader,unsigned(p.mixed),
          (unsigned long long)(((t[1]-t[0])&mask)*period),
          (unsigned long long)(((t[2]-t[1])&mask)*period));
      if(n<=0 || size_t(n)>=sizeof(line)-pos)return;
      pos+=size_t(n);
    }
    __android_log_write(ANDROID_LOG_ERROR,"HarbourGPU",line);
  }
}
