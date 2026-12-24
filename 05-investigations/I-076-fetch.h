#pragma once
#include <cstdint>
#include <cstring>
// Diagnostic only. Distances and addresses stay local to the command processor.
namespace harbour_fetch {
struct Draw {
  uint32_t a94{},a95{},base{},lo{},hi{},count{},kind{},divisor{},bias{};
  bool simple{};
};
// This guard is only for the pinned a405 shader's auto-indexed vertex path.
// For i in [0,65535], (i+0.5)/32 stays at least 1/64 from an integer.
// Slot 95 reads one of 32 four-word records, slot 94 one 21-word record per 32 vertices.
inline bool isolated(const Draw& p, uint64_t dst, uint64_t bytes) {
  constexpr uint64_t limit=1ull<<29;
  if(!p.simple || p.kind || !p.count || p.count>65536 || p.base || p.lo ||
     p.hi<p.count-1 || p.divisor!=0x42000000u || p.bias!=0x3f000000u ||
     dst>=limit || !bytes || bytes>limit-dst)return false;
  auto outside=[&](uint32_t words,uint64_t length) {
    uint64_t start=uint64_t(words)*4;
    return start+length<=limit && (dst+bytes<=start || dst>=start+length);
  };
  return outside(p.a94,84*((p.count+31)/32)) && outside(p.a95,32*16);
}
struct Histogram {
  unsigned hits{}, automatic{}, small{}, wide{}, other{}, invalid{}, constants{},
      high{}, overlap94{}, overlap95{}, both{}, clear{};
  uint32_t first_div{}, first_bias{}, same{};
  static constexpr int64_t limit=1ll<<29;
  void check(const Draw& p, uint64_t dst, uint64_t bytes) {
    if(!hits) { first_div=p.divisor; first_bias=p.bias; }
    ++hits;
    same+=p.divisor==first_div && p.bias==first_bias;
    uint64_t top=0;
    switch(p.kind) {
      case 0: ++automatic; top=p.count?p.count-1:0; break;
      case 1: ++small; top=65535; break;
      case 2: ++wide; top=0xffffff; break;
      default: ++other; break;
    }
    if(!p.simple || !p.count || p.kind>2 || p.lo>p.hi || !bytes ||
       dst>=limit || bytes>limit-dst) { ++invalid; return; }
    float div,bias;
    std::memcpy(&div,&p.divisor,4);
    std::memcpy(&bias,&p.bias,4);
    if(!(div>=1 && div<=65536 && div==float(uint32_t(div)) && bias>=0 && bias<=1)) {
      ++constants; return;
    }
    // Conservative screening envelope only, not permission to reorder.
    top+=(p.base & 0xffffffu);
    if(top>0xffffffu)top=0xffffffu;
    if(top>p.hi)top=p.hi;
    if(top<p.lo)top=p.lo;
    if(top>0xffffffu) { ++invalid; return; }
    high+=top>65535;
    const int64_t pad=8+int64_t(top/1024);
    const int64_t first94=int64_t(p.a94)*4;
    const int64_t end94=first94+84*(int64_t((top+pad)/uint32_t(div))+2);
    const int64_t first95=int64_t(p.a95)*4-16*pad;
    const int64_t end95=int64_t(p.a95)*4+16*(int64_t(div)+pad+1);
    if(first95<0 || end94>limit || end95>limit) { ++invalid; return; }
    const bool x=int64_t(dst)<end94 && first94<int64_t(dst+bytes);
    const bool y=int64_t(dst)<end95 && first95<int64_t(dst+bytes);
    if(x && y)++both;
    else if(x)++overlap94;
    else if(y)++overlap95;
    else ++clear;
  }
};
}
