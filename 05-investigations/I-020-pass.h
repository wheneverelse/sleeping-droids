// Alternate sampler included by Slices.
#ifdef HARBOUR_MATRIX
static constexpr unsigned first_cut=6;
static constexpr const char* pass_label="latepass";
#else
static constexpr unsigned first_cut=7;
static constexpr const char* pass_label="passmap";
#endif
static constexpr unsigned stride=8, capacity=48, queries=limits+2*capacity;
static inline thread_local std::unordered_map<VkPipeline,uint64_t> shaders;
struct Pass {
  uint64_t shader, elements;
  unsigned index, segment, draws, area, loads;
  bool mixed;
};
Pass passes[capacity]{};
unsigned phase=0, used=0, ordinal=0, previous_loads=0, area=0;
uint64_t shader=0;
Pass* current=nullptr;

void before(VkCommandBuffer, unsigned tag, unsigned x, unsigned y, unsigned z) {
  dispatch(tag & 255,x,y,z);
}
void after(VkCommandBuffer, unsigned) {}
void bind(VkPipeline pipeline) {
  auto it=shaders.find(pipeline);
  shader=it==shaders.end()?0:it->second;
}
void begin_pass(VkCommandBuffer cmd) {
  if(cuts<first_cut || used>=capacity || ordinal++%stride!=phase)return;
  current=&passes[used];
  current->index=ordinal-1;
  current->segment=cuts+1;
  current->loads=count.calls[4]-previous_loads;
  stamp(cmd,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,pool,2+limits+2*used);
}
void observe(uint64_t elements) {
  if(!current)return;
  if(!current->draws)current->shader=shader;
  else if(current->shader!=shader)current->mixed=true;
  ++current->draws;
  current->elements+=elements;
  if(current->area<area)current->area=area;
}
void end_pass(VkCommandBuffer cmd) {
  previous_loads=count.calls[4];
  if(!current)return;
  stamp(cmd,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,pool,3+limits+2*used);
  ++used;
  current=nullptr;
}
void report_pairs(uint64_t serial,uint64_t mask,double period,
                  PFN_vkGetQueryPoolResults read,VkDevice device) const {
  uint64_t ticks[2*capacity];
  if(!used || read(device,pool,2+limits,2*used,sizeof(ticks),ticks,sizeof(uint64_t),
                   VK_QUERY_RESULT_64_BIT)!=VK_SUCCESS)return;
  char line[3600];
  size_t pos=std::snprintf(line,sizeof(line),"%s=%llu",pass_label,(unsigned long long)serial);
  for(unsigned i=0;i<used;++i){
    const auto& p=passes[i];
    int n=std::snprintf(line+pos,sizeof(line)-pos," %u,%u,%llx,%u,%u,%llu,%u,%u,%llu",
        p.index,p.segment,(unsigned long long)p.shader,unsigned(p.mixed),p.draws,
        (unsigned long long)p.elements,p.area,p.loads,
        (unsigned long long)(((ticks[2*i+1]-ticks[2*i])&mask)*period));
    if(n<=0 || size_t(n)>=sizeof(line)-pos)return;
    pos+=size_t(n);
  }
  __android_log_write(ANDROID_LOG_ERROR,"HarbourGPU",line);
}
