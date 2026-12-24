// Included in Slices. Never log object handles or guest addresses.
struct Target {
  VkFramebuffer fb{};
  VkRenderPass pass{};
  VkImageView views[10]{};
  unsigned colors{};
  bool known{};
  bool same(const Target& b) const {
    if(!known || !b.known || fb!=b.fb || pass!=b.pass || colors!=b.colors)return false;
    for(unsigned i=0;i<10;++i)if(views[i]!=b.views[i])return false;
    return true;
  }
};
struct Breaks {
  VkBuffer shared{};
  Target last{};
  bool same{}, target{}, previous{}, bound{};
  unsigned mask{}, draws{}, runs{}, longest{};
  unsigned all[9]{}, hot[9]{}, adjacent[9]{};
  uint64_t end{};
  bool consecutive{};
  void enter(Target t) {
    same=last.same(t);
    last=t;
    draws=0;
    target=false;
  }
  void render(const VkRenderingInfo& r) {
    Target t{};
    if(r.colorAttachmentCount<=8) {
      t.known=true;
      t.colors=r.colorAttachmentCount;
      for(unsigned i=0;i<t.colors;++i)t.views[i]=r.pColorAttachments[i].imageView;
      if(r.pDepthAttachment)t.views[8]=r.pDepthAttachment->imageView;
      if(r.pStencilAttachment)t.views[9]=r.pStencilAttachment->imageView;
    }
    enter(t);
  }
  void copy(VkBuffer dst, unsigned n, const VkBufferCopy* regions) {
    if(dst!=shared) { mask|=2; return; }
    for(unsigned i=0;i<n;++i) {
      const auto& r=regions[i];
      if(!(mask&1))consecutive=end && end==r.dstOffset;
      end=r.dstOffset+r.size;
    }
    mask|=1;
  }
  void draw(uint64_t elements) {
    ++draws;
    target=draws==1 && bound && elements==2400;
  }
  void add(unsigned* v) {
    ++v[0];
    v[1]+=same;
    v[2]+=!!(mask&1);
    v[3]+=!!(mask&2);
    v[4]+=!!(mask&4);
    v[5]+=!!(mask&8);
    v[6]+=!!(mask&16);
    v[7]+=same && (mask&15)==1;
    v[8]+=same && (mask&15)==1 && consecutive;
  }
  void finish(unsigned cuts) {
    if(cuts==7) {
      add(all);
      if(target) {
        add(hot);
        if(previous)add(adjacent);
        ++runs;
        if(runs>longest)longest=runs;
      } else runs=0;
    }
    previous=target && cuts==7;
    mask=0;
    consecutive=false;
  }
  void report(uint64_t serial) const {
    char line[512];
    int pos=std::snprintf(line,sizeof(line),"break8=%llu %u", (unsigned long long)serial,longest);
    for(const auto* group : {all,hot,adjacent}) {
      for(unsigned i=0;i<9;++i)pos+=std::snprintf(line+pos,sizeof(line)-pos," %u",group[i]);
    }
    __android_log_write(ANDROID_LOG_ERROR,"HarbourGPU",line);
  }
} breaks;
