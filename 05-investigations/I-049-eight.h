// Included in Slices. Sample the gap before a pass and the pass as a pair.
#ifdef HARBOUR_SEVEN
static constexpr unsigned target=6, capacity=96;
static constexpr const char* pair_format="seven=%llu";
#elif defined(HARBOUR_NINE)
static constexpr unsigned target=8, capacity=96;
static constexpr const char* pair_format="nine=%llu";
#else
static constexpr unsigned target=7, capacity=64;
static constexpr const char* pair_format="eight=%llu";
#endif
static constexpr unsigned stride=4, queries=limits+3*capacity;
static inline thread_local std::unordered_map<VkPipeline,uint64_t> shaders;
static inline thread_local std::unordered_map<VkPipeline,unsigned> external;
#ifdef HARBOUR_BREAKS
#include "harbour_breaks.h"
#endif
#ifdef HARBOUR_TEXTURE
#include "harbour_loads.h"
#endif
#ifdef HARBOUR_RANK9
uint64_t bound_pixel{};
#endif
struct Pair {
#ifdef HARBOUR_RANK9
  uint64_t first{}, second{}, elements{};
  unsigned max_area{}, guest_draws{}, overflow{};
#endif
  unsigned dispatch_mask{}, dispatches{}, copies{}, draws{}, families{};
};
Pair pairs[capacity]{};
unsigned phase=0, used=0, ordinal=0, area=0, family=0;
Pair* pending=nullptr;
Pair* current=nullptr;
void bind(VkPipeline pipeline) {
  auto ext=external.find(pipeline);
  auto guest=shaders.find(pipeline);
#ifdef HARBOUR_BREAKS
  breaks.bound=ext==external.end() && guest!=shaders.end() && guest->second==0xb2d46241bf5bf01aULL;
#endif
  family=ext!=external.end() ? ext->second :
      guest==shaders.end() ? 0 : guest->second==UINT64_MAX ? 1 : 2;
#ifdef HARBOUR_RANK9
  bound_pixel=family==2 ? guest->second : 0;
#endif
}
void before(VkCommandBuffer, unsigned tag, unsigned x, unsigned y, unsigned z) {
#ifdef HARBOUR_TEXTURE
  texture8(tag);
#endif
  unsigned kind=tag&255;
#ifdef HARBOUR_BREAKS
  breaks.mask|=4;
#endif
  dispatch(kind,x,y,z);
  if(pending) {
    pending->dispatch_mask |= 1u<<kind;
    ++pending->dispatches;
  }
}
void after(VkCommandBuffer, unsigned) {}
void mark8(VkCommandBuffer cmd, unsigned part) {
  stamp(cmd,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,pool,2+limits+3*used+part);
}
void begin_pass(VkCommandBuffer cmd) {
  if(!pending)return;
  current=pending;
  pending=nullptr;
  current->copies=count.copies-current->copies;
  mark8(cmd,1);
}
void observe([[maybe_unused]] uint64_t elements) {
#ifdef HARBOUR_BREAKS
  breaks.draw(elements);
#endif
  if(!current)return;
#ifdef HARBOUR_RANK9
  if(family==2) {
    auto& p=*current;
    ++p.guest_draws;
    p.elements+=elements;
    if(area>p.max_area)p.max_area=area;
    if(!bound_pixel)p.overflow=1;
    else if(!p.first)p.first=bound_pixel;
    else if(bound_pixel!=p.first) {
      if(!p.second)p.second=bound_pixel;
      else if(bound_pixel!=p.second)p.overflow=1;
    }
  }
#endif
  ++current->draws;
  current->families |= 1u<<family;
}
void end_pass(VkCommandBuffer cmd) {
#ifdef HARBOUR_BREAKS
  breaks.finish(cuts);
#endif
  if(current) {
    mark8(cmd,2);
    ++used;
    current=nullptr;
  }
  // The cut advances after this hook. The last segment has no upper draw limit.
  if (!((cuts+1==target && count.draws>=target*256) ||
        (cuts==target && (target==limits || count.draws<(target+1)*256)))) return;
  if(ordinal++%stride!=phase || used>=capacity)return;
  pending=&pairs[used];
  pending->copies=count.copies;
  mark8(cmd,0);
}
void report_pairs(uint64_t serial,uint64_t mask,double period,
                  PFN_vkGetQueryPoolResults read,VkDevice device) const {
#ifdef HARBOUR_BREAKS
  breaks.report(serial);
#endif
#ifdef HARBOUR_TEXTURE
  report8(serial);
#endif
  uint64_t ticks[3*capacity];
  unsigned total=3*used;
#ifdef HARBOUR_NINE
  if(pending)total+=2;
#endif
  if(!used || read(device,pool,2+limits,total,sizeof(ticks),ticks,sizeof(uint64_t),
                   VK_QUERY_RESULT_64_BIT)!=VK_SUCCESS)return;
#ifdef HARBOUR_NINE
  if(pending) {
    auto* tail=ticks+3*used;
    __android_log_print(ANDROID_LOG_ERROR,"HarbourGPU","tail9=%llu %u,%u,%u,%llu",
        (unsigned long long)serial,pending->dispatch_mask,pending->dispatches,
        count.copies-pending->copies,(unsigned long long)(((tail[1]-tail[0])&mask)*period));
  }
#endif
  char line[3800];
  size_t pos=std::snprintf(line,sizeof(line),pair_format,(unsigned long long)serial);
  for(unsigned i=0;i<used;++i) {
    auto& p=pairs[i];
    auto* t=ticks+3*i;
    int n=std::snprintf(line+pos,sizeof(line)-pos," %u,%u,%u,%u,%u,%llu,%llu",
        p.dispatch_mask,p.dispatches,p.copies,p.draws,p.families,
        (unsigned long long)(((t[1]-t[0])&mask)*period),
        (unsigned long long)(((t[2]-t[1])&mask)*period));
    if(n<=0 || size_t(n)>=sizeof(line)-pos)return;
    pos+=size_t(n);
  }
  __android_log_write(ANDROID_LOG_ERROR,"HarbourGPU",line);
#ifdef HARBOUR_RANK9
  // Keep metadata separate from the timestamp stream and below logcat's line limit.
  for(unsigned start=0;start<used;start+=40) {
    pos=std::snprintf(line,sizeof(line),"rank%u=%llu %u",target+1,(unsigned long long)serial,start);
    for(unsigned i=start;i<used && i<start+40;++i) {
      const auto& p=pairs[i];
      int n=std::snprintf(line+pos,sizeof(line)-pos," %llx,%llx,%u,%u,%u,%llu",
          (unsigned long long)p.first,(unsigned long long)p.second,p.overflow,
          p.guest_draws,p.max_area,(unsigned long long)p.elements);
      if(n<=0 || size_t(n)>=sizeof(line)-pos)return;
      pos+=size_t(n);
    }
    __android_log_write(ANDROID_LOG_ERROR,"HarbourGPU",line);
  }
#endif
}
