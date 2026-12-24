// harbour - ReXGlue Recompiled Project

#include "generated/default/harbour_init.h"

#include "harbour_app.h"

REX_DEFINE_APP(harbour, HarbourApp::Create)

#ifdef __ANDROID__
#include <chrono>
#include <thread>
#include <rex/hook.h>
#include <rex/ppc/context.h>
#include <rex/ppc/func.h>

// SDNX identified this D3D fence poll. The recompiler emits no ARM delay
// for the Xbox db16cyc instructions. Keep short waits cheap, then back off.
REX_EXTERN(__imp__sub_82BB83F0);

REX_HOOK_RAW(sub_82BB83F0) {
  static thread_local unsigned pending = 0;
  __imp__sub_82BB83F0(ctx, base);
  if (ctx.r3.u32 == 0) {
    pending = 0;
  } else if (++pending >= 4) {
    std::this_thread::sleep_for(std::chrono::microseconds(40));
    pending = 0;
  }
}
#endif

#ifdef __ANDROID__
#include <cstdlib>

// SDNX traced bits 8-11 of this build's flip argument to the vblank interval.
// Keep the guest clock at 60 Hz. The original two-vblank interval is 30 FPS.
REX_EXTERN(__imp__sub_82BBC580);
REX_HOOK_RAW(sub_82BBC580) {
  static const int target = [] {
    const char* value = std::getenv("HARBOUR_PRESENT_HZ");
    return value ? std::atoi(value) : 30;
  }();
  const unsigned interval = (ctx.r3.u32 >> 8) & 15;
  if (target == 0) {
    ctx.r3.u64 &= ~0xF00ull;
  } else if (target == 60 && interval > 1) {
    ctx.r3.u64 = (ctx.r3.u64 & ~0xF00ull) | 0x100;
  }
  __imp__sub_82BBC580(ctx, base);
}
#endif
