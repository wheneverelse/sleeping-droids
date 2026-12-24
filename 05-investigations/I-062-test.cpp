#include "I-062-compare.h"
#include <cassert>
#include <utility>
using namespace harbour_check;
int main() {
  static std::array<uint32_t,pixels*layers> a{}, b{};
  static History state;
  assert(!compare(a.data(),b.data(),false).count);
  assert(!compare(a.data(),a.data(),true).mask);
  b.back() = 0x01000000u;
  auto d = compare(a.data(),b.data(),false);
  assert(d.count == 1 && d.mask == 32);
  b.back() = 0;
  for (unsigned i=0; i<a.size(); ++i) a[i]=i/pixels;
  b=a;
  for (unsigned i=0; i<pixels; ++i) std::swap(b[i],b[3*pixels+i]);
  d=compare(a.data(),b.data(),false);
  assert(d.count==2*pixels && d.mask==9);
  d=compare(a.data(),a.data(),true);
  assert(d.count==5*pixels && d.mask==62);
  assert(!state.observe(1,a.data(),d));
  assert(state.observe(1,a.data(),d) && !d.count);
  assert(state.observe(1,b.data(),d) && d.count==2*pixels && d.mask==9);
  assert(!state.observe(2,a.data(),d) && !d.count);
  assert(!state.observe(0,b.data(),d));
  assert(!state.observe(0,a.data(),d));
}
