#pragma once
namespace harbour_shader {
template<class Info> inline void inspect(uint64_t hash,uint64_t mod,const Info& info) {
  switch(hash) {
    case 0xa9a071effde06a9cULL:
    case 0xe81e6c22e281a024ULL:
    case 0x7efb5ed4feac42b2ULL:
    case 0x44d5d67fec9a7470ULL:
    case 0xb2d46241bf5bf01aULL: break;
    default: return;
  }
  char path[192];
  std::snprintf(path,sizeof(path),"/sdcard/Android/data/com.rexauto.port.harbour/files/i023/%016llx-%016llx.spv",
                (unsigned long long)hash,(unsigned long long)mod);
  if (auto* f=std::fopen(path,"wb")) {
    std::fwrite(info.pCode,1,info.codeSize,f);
    std::fclose(f);
  }
}
}
