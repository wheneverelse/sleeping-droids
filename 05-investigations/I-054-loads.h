// Included in Slices. The index is the one-based ordinal of the next render pass.
struct TaggedLoad {
  unsigned pass;
  harbour_texture::Load info;
};
std::vector<TaggedLoad> tex8;
void texture8(unsigned tag) {
  if(cuts!=target || (tag&255)!=4)return;
  unsigned index=tag>>8;
  if(index && index<=harbour_texture::pending.size())
    tex8.push_back({ordinal,harbour_texture::pending[index-1]});
}
void report8(uint64_t serial) const {
  for(size_t start=0;start<tex8.size();start+=32) {
    char line[3600];
    size_t pos=std::snprintf(line,sizeof(line),"tex%u=%llu %zu",target+1,
                            (unsigned long long)serial,start);
    for(size_t i=start;i<tex8.size() && i<start+32;++i) {
      auto& t=tex8[i];
      auto& a=t.info;
      int n=std::snprintf(line+pos,sizeof(line)-pos,
          " %u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u",
          t.pass,a.id,a.source,a.width,a.height,a.format,a.shader,a.tiled,a.endian,
          a.level,a.convert,a.groups,a.cause,a.resolve,a.age,a.direct);
      if(n<=0 || size_t(n)>=sizeof(line)-pos)return;
      pos+=size_t(n);
    }
    __android_log_write(ANDROID_LOG_ERROR,"HarbourGPU",line);
  }
}
