#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
export JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home"
runtime=$root/.local/runtime
host=$root/.local/host
android=$host/android
expected=82e49d766de980b04d92b91f5dcd2a52fd7a69086b10fae9b80595a972de5e79
echo "$expected  .local/game/default.xex" | shasum -a 256 -c -
if [[ ! -x .local/v10/mac-arm64/bin/rexglue ]]; then
    curl -fLSs https://github.com/rexglue/rexglue-sdk/releases/download/v0.10.0/rexglue-sdk-0.10.0-mac-arm64.zip -o .local/v10.zip
    unzip -qo .local/v10.zip -d .local/v10
fi
cd 02-recomp
if [[ ! -f generated/default/sources.cmake || retail.toml -nt generated/default/sources.cmake || harbour_manifest.toml -nt generated/default/sources.cmake ]]; then
    ../.local/v10/mac-arm64/bin/rexglue codegen harbour_manifest.toml
fi
cd "$root"
if [[ ! -d "$host" ]]; then
    git clone https://github.com/Player124413/rexauto.git "$host"
    git -C "$host" checkout --detach dac49b331f2632f0b050f469e35747721300b8b2
fi
if [[ ! -d "$runtime" ]]; then
    git clone --depth 1 --branch v0.10.0 https://github.com/rexglue/rexglue-sdk.git "$runtime"
fi
if [[ ! -f "$runtime/.prepared" ]]; then
    git -C "$runtime" submodule update --init --depth 1 -j 8
    for kind in base android android-perf tolerant-dispatch android-custom-vulkan fps-cap android-quiet signal-chain join-once; do
        suffix="-$kind"
        if [[ "$kind" == base ]]; then suffix=""; fi
        patch="$android/patches/rexglue-sdk-v0.10.0$suffix.patch"
        if ! git -C "$runtime" apply --reverse --check "$patch" 2>/dev/null; then
            git -C "$runtime" apply --whitespace=nowarn "$patch"
        fi
    done
    touch "$runtime/.prepared"
fi
exponent="$root/02-recomp/texture-exponent.patch"
if ! git -C "$runtime" apply --reverse --check "$exponent" 2>/dev/null; then
    git -C "$runtime" apply "$exponent"
fi
lighting="$root/02-recomp/integer-lighting.patch"
if ! git -C "$runtime" apply --reverse --check "$lighting" 2>/dev/null; then
    git -C "$runtime" apply "$lighting"
fi
java=app/src/main/java/org/libsdl/app
mkdir -p "$android/$java"
cp "$runtime/thirdparty/sdl3/android-project/$java/"*.java "$android/$java/"
readout="$root/02-recomp/driver-readout.patch"
if git -C "$runtime" apply --reverse --check "$readout" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$readout"
fi
driver_host="$root/05-investigations/I-015-loader.patch"
driver_sdk="$root/05-investigations/I-015-identity.patch"
if git -C "$host" apply --reverse --check "$driver_host" 2>/dev/null; then
    git -C "$host" apply --reverse "$driver_host"
fi
if git -C "$runtime" apply --reverse --check "$driver_sdk" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$driver_sdk"
fi
pass_patch="$root/05-investigations/I-010-pass.patch"
if git -C "$host" apply --reverse --check "$pass_patch" 2>/dev/null; then
    git -C "$host" apply --reverse "$pass_patch"
fi
if ! git -C "$host" apply --reverse --check "$root/02-recomp/native.patch" 2>/dev/null; then
    git -C "$host" apply "$root/02-recomp/native.patch"
fi
if ! git -C "$host" apply --reverse --check "$root/02-recomp/startup-values.patch" 2>/dev/null; then
    git -C "$host" apply "$root/02-recomp/startup-values.patch"
fi
bash _tools/stage.sh
if ! git -C "$host" apply --reverse --check "$root/01-launcher/packaging.patch" 2>/dev/null; then
    git -C "$host" apply "$root/01-launcher/packaging.patch"
fi
public_patch="$root/02-recomp/public-play.patch"
if git -C "$runtime" apply --reverse --check "$public_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$public_patch"
fi
merge_patch="$root/05-investigations/I-077-merge.patch"
if git -C "$runtime" apply --reverse --check "$merge_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$merge_patch"
fi
fetch_bounds_patch="$root/05-investigations/I-076-fetch.patch"
if git -C "$runtime" apply --reverse --check "$fetch_bounds_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$fetch_bounds_patch"
fi
rm -f "$runtime/src/graphics/harbour_fetch.h"
packet_patch="$root/05-investigations/I-075-packet.patch"
if git -C "$runtime" apply --reverse --check "$packet_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$packet_patch"
fi
rm -f "$runtime/include/rex/graphics/vulkan/harbour_packet.h"
overlap_patch="$root/05-investigations/I-074-overlap.patch"
if git -C "$runtime" apply --reverse --check "$overlap_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$overlap_patch"
fi
rm -f "$runtime/src/graphics/harbour_overlap.h"
late_patch="$root/05-investigations/I-073-late.patch"
if git -C "$runtime" apply --reverse --check "$late_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$late_patch"
fi
screen_patch="$root/05-investigations/I-068-screen.patch"
if git -C "$runtime" apply --reverse --check "$screen_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$screen_patch"
fi
rm -f "$runtime/src/graphics/harbour_screen.h"
display_patch="$root/05-investigations/I-067-display.patch"
if git -C "$runtime" apply --reverse --check "$display_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$display_patch"
fi
rm -f "$runtime/src/graphics/harbour_display32.h"
ready_patch="$root/05-investigations/I-065-ready.patch"
if git -C "$runtime" apply --reverse --check "$ready_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$ready_patch"
fi
rm -f "$runtime/src/graphics/harbour_ready.h"
hotindex_patch="$root/05-investigations/I-064-index.patch"
if git -C "$runtime" apply --reverse --check "$hotindex_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$hotindex_patch"
fi
texcheck_patch="$root/05-investigations/I-062-readback.patch"
if git -C "$runtime" apply --reverse --check "$texcheck_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$texcheck_patch"
fi
rm -f "$runtime/src/graphics/harbour_readback.h" "$runtime/src/graphics/harbour_compare.h"
gaps_patch="$root/05-investigations/I-088-gaps.patch"
if git -C "$runtime" apply --reverse --check "$gaps_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$gaps_patch"
fi
bridge_patch="$root/05-investigations/I-088-bridge.patch"
if git -C "$runtime" apply --reverse --check "$bridge_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$bridge_patch"
fi
owner_patch="$root/05-investigations/I-088-owner.patch"
if git -C "$runtime" apply --reverse --check "$owner_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$owner_patch"
fi
poll_lock_patch="$root/05-investigations/I-087-lock.patch"
if git -C "$runtime" apply --reverse --check "$poll_lock_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$poll_lock_patch"
fi
poll_patch="$root/05-investigations/I-087-poll.patch"
if git -C "$runtime" apply --reverse --check "$poll_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$poll_patch"
fi
wait_patch="$root/05-investigations/I-057-wait.patch"
if git -C "$runtime" apply --reverse --check "$wait_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$wait_patch"
fi
rm -f "$runtime/src/graphics/harbour_wait.h"
linear_store_patch="$root/05-investigations/I-090-linear.patch"
if git -C "$runtime" apply --reverse --check "$linear_store_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$linear_store_patch"
fi
increment_patch="$root/05-investigations/I-089-increment.patch"
if git -C "$runtime" apply --reverse --check "$increment_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$increment_patch"
fi
fixed_patch="$root/05-investigations/I-082-fixed.patch"
if git -C "$runtime" apply --reverse --check "$fixed_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$fixed_patch"
fi
vector_patch="$root/05-investigations/I-081-vector.patch"
if git -C "$runtime" apply --reverse --check "$vector_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$vector_patch"
fi
rm -f "$runtime/src/graphics/harbour_vdepth.h" "$runtime/src/graphics/harbour_vcolor.h"
zwrite_patch="$root/05-investigations/I-056-write.patch"
if git -C "$runtime" apply --reverse --check "$zwrite_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$zwrite_patch"
fi
rm -f "$runtime/src/graphics/harbour_zwrite.h"
depth8_patch="$root/05-investigations/I-055-depth.patch"
if git -C "$runtime" apply --reverse --check "$depth8_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$depth8_patch"
fi
loads8_patch="$root/05-investigations/I-054-loads.patch"
watch8_patch="$root/05-investigations/I-033-texture.patch"
if git -C "$runtime" apply --reverse --check "$loads8_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$loads8_patch"
    git -C "$runtime" apply --reverse --exclude=src/graphics/vulkan/texture_cache.cpp "$watch8_patch"
fi
retry_patch="$root/05-investigations/I-053-retry.patch"
if git -C "$runtime" apply --reverse --check "$retry_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$retry_patch"
fi
resident_patch="$root/05-investigations/I-052-resident.patch"
if git -C "$runtime" apply --reverse --check "$resident_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$resident_patch"
fi
ahead_patch="$root/05-investigations/I-051-ahead.patch"
if git -C "$runtime" apply --reverse --check "$ahead_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$ahead_patch"
fi
breaks_patch="$root/05-investigations/I-050-breaks.patch"
if git -C "$runtime" apply --reverse --check "$breaks_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$breaks_patch"
fi
eight_patch="$root/05-investigations/I-049-eight.patch"
if git -C "$runtime" apply --reverse --check "$eight_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$eight_patch"
fi
hold_patch="$root/05-investigations/I-048-hold.patch"
if git -C "$runtime" apply --reverse --check "$hold_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$hold_patch"
fi
guard_patch="$root/05-investigations/I-059-guard.patch"
if git -C "$runtime" apply --reverse --check "$guard_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$guard_patch"
elif git -C "$runtime" apply --reverse --check --include=src/system/xmemory.cpp "$guard_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse --include=src/system/xmemory.cpp "$guard_patch"
fi
neighbours_patch="$root/05-investigations/I-058-neighbours.patch"
if git -C "$runtime" apply --reverse --check "$neighbours_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$neighbours_patch"
fi
alias_patch="$root/05-investigations/I-048-alias.patch"
if git -C "$runtime" apply --reverse --check "$alias_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$alias_patch"
fi
focus_patch="$root/05-investigations/I-047-focus.patch"
if git -C "$runtime" apply --reverse --check "$focus_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$focus_patch"
fi
page_patch="$root/05-investigations/I-044-device.patch"
if git -C "$runtime" apply --reverse --check "$page_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$page_patch"
fi
range_patch="$root/05-investigations/I-043-range.patch"
if git -C "$runtime" apply --reverse --check "$range_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$range_patch"
fi
draw_patch="$root/05-investigations/I-041-draw.patch"
if git -C "$runtime" apply --reverse --check "$draw_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$draw_patch"
fi
play_patch="$root/05-investigations/I-038-play.patch"
if git -C "$runtime" apply --reverse --check "$play_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$play_patch"
fi
multi_patch="$root/05-investigations/I-040-multi.patch"
if git -C "$runtime" apply --reverse --check "$multi_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$multi_patch"
fi
rgba_patch="$root/05-investigations/I-039-rgba8.patch"
if git -C "$runtime" apply --reverse --check "$rgba_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$rgba_patch"
fi
rm -f "$runtime/src/graphics/harbour_rgba.h"
fused_patch="$root/05-investigations/I-038-fused.patch"
if git -C "$runtime" apply --reverse --check "$fused_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$fused_patch"
fi
rm -f "$runtime/src/graphics/harbour_lighting.h"
resolve_trace_patch="$root/05-investigations/I-037-resolve.patch"
if git -C "$runtime" apply --reverse --check "$resolve_trace_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$resolve_trace_patch"
fi
rm -f "$runtime/src/graphics/harbour_resolve.h"
wide_patch="$root/05-investigations/I-036-wide.patch"
if git -C "$runtime" apply --reverse --check "$wide_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$wide_patch"
fi
rm -f "$runtime/src/graphics/harbour_direct64.h"
direct_patch="$root/05-investigations/I-035-direct.patch"
if git -C "$runtime" apply --reverse --check "$direct_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$direct_patch"
fi
rm -f "$runtime/src/graphics/harbour_direct32.h"
loader_patch="$root/05-investigations/I-034-loaders.patch"
if git -C "$runtime" apply --reverse --check "$loader_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$loader_patch"
fi
rm -f "$runtime/src/graphics/harbour_loaders.h"
texture_watch="$root/02-recomp/texture-watch.patch"
if ! git -C "$runtime" apply --reverse --check "$texture_watch" 2>/dev/null; then
    git -C "$runtime" apply "$texture_watch"
fi
texture_probe="$root/05-investigations/I-033-texture.patch"
if git -C "$runtime" apply --reverse --check "$texture_probe" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$texture_probe"
fi
rm -f "$runtime/src/graphics/harbour_texture.h"
gap_patch="$root/05-investigations/I-032-gaps.patch"
if git -C "$runtime" apply --reverse --check "$gap_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$gap_patch"
fi
index_patch="$root/05-investigations/I-030-index.patch"
if git -C "$runtime" apply --reverse --check "$index_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$index_patch"
fi
origins_patch="$root/05-investigations/I-026-origins.patch"
if git -C "$runtime" apply --reverse --check "$origins_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$origins_patch"
fi
rm -f "$runtime/src/graphics/harbour_origins.h"
route_patch="$root/05-investigations/I-027-route.patch"
if git -C "$runtime" apply --reverse --check "$route_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$route_patch"
fi
linear_patch="$root/05-investigations/I-025-linear.patch"
if git -C "$runtime" apply --reverse --check "$linear_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$linear_patch"
fi
sign_patch="$root/05-investigations/I-024-signs.patch"
if git -C "$runtime" apply --reverse --check "$sign_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$sign_patch"
fi
rm -f "$runtime/src/graphics/harbour_signs.h"
shader_patch="$root/05-investigations/I-023-shader.patch"
if git -C "$runtime" apply --reverse --check "$shader_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$shader_patch"
fi
rm -f "$runtime/src/graphics/harbour_shader.h"
area_patch="$root/05-investigations/I-021-area.patch"
if git -C "$runtime" apply --reverse --check "$area_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$area_patch"
fi
passmap="$root/05-investigations/I-020-pass.patch"
if git -C "$runtime" apply --reverse --check "$passmap" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$passmap"
fi
group_patch="$root/05-investigations/I-019-group.patch"
if git -C "$runtime" apply --reverse --check "$group_patch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$group_patch"
fi
narrow="$root/05-investigations/I-014-narrow.patch"
if git -C "$runtime" apply --reverse --check "$narrow" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$narrow"
fi
handoff="$root/02-recomp/handoff.patch"
if git -C "$runtime" apply --reverse --check "$handoff" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$handoff"
fi
two="$root/05-investigations/I-013-two.patch"
if git -C "$runtime" apply --reverse --check "$two" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$two"
fi
paint="$root/05-investigations/I-013-paint.patch"
if git -C "$runtime" apply --reverse --check "$paint" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$paint"
fi
counter="$root/02-recomp/present-counter.patch"
if git -C "$runtime" apply --reverse --check "$counter" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$counter"
fi
dispatch="$root/05-investigations/I-017-dispatch.patch"
if git -C "$runtime" apply --reverse --check "$dispatch" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$dispatch"
fi
slices="$root/05-investigations/I-016-slices.patch"
if git -C "$runtime" apply --reverse --check "$slices" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$slices"
fi
gpu_probe="$root/05-investigations/I-011-gpu.patch"
if git -C "$runtime" apply --reverse --check "$gpu_probe" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$gpu_probe"
fi
bind="$root/05-investigations/I-010-bind.patch"
if git -C "$runtime" apply --reverse --check "$bind" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$bind"
fi
reset="$root/05-investigations/I-010-reset.patch"
if git -C "$runtime" apply --reverse --check "$reset" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$reset"
fi
detail="$root/05-investigations/I-010-submit.patch"
if git -C "$runtime" apply --reverse --check "$detail" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$detail"
fi
# Keep the base patch reversible on previously staged SDKs.
default_cap="$root/02-recomp/present-default.patch"
if git -C "$runtime" apply --reverse --check "$default_cap" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$default_cap"
fi
if ! git -C "$runtime" apply --reverse --check "$root/02-recomp/pacing.patch" 2>/dev/null; then
    git -C "$runtime" apply "$root/02-recomp/pacing.patch"
fi
git -C "$runtime" apply "$default_cap"
# Diagnostic variants are opt-in. A normal rebuild removes all experiments.
bench=${HARBOUR_BENCH:-}
bash _tools/driver_inputs.sh
driver_dir="$root/.local/driver-lab/loader"
use_driver=0
use_slices=0
use_passmap=0
use_area=0
use_linear=0
use_index=0
use_wait=0
if [[ "$bench" == waitplay ]]; then use_wait=1; bench=zwriteplay; fi
use_texcheck=0
if [[ "$bench" == texcheckplay ]]; then use_texcheck=1; bench=nineplay; fi
use_merge=0
if [[ "$bench" == mergeplay ]]; then use_merge=1; bench=fetchboundsplay; fi
use_fetch_bounds=0
if [[ "$bench" == fetchboundsplay ]]; then use_fetch_bounds=1; bench=packetplay; fi
use_packet=0
if [[ "$bench" == packetplay ]]; then use_packet=1; bench=overlapplay; fi
use_overlap=0
if [[ "$bench" == overlapplay ]]; then use_overlap=1; bench=lateplay; fi
use_late=0
if [[ "$bench" == lateplay ]]; then use_late=1; bench=rank9play; fi
use_seven=0
if [[ "$bench" == rank7play ]]; then use_seven=1; bench=rank9play; fi
use_rank9=0
if [[ "$bench" == rank9play ]]; then use_rank9=1; bench=nineplay; fi
use_nine=0
if [[ "$bench" == nineplay ]]; then use_nine=1; bench=zwriteplay; fi
use_poll=0
if [[ "$bench" == odinpoll ]]; then use_poll=1; use_wait=1; bench=odinplay; fi
use_place=0
if [[ "$bench" == odinresponse ]]; then use_place=2; bench=odinplay; fi
if [[ "$bench" == odinplace ]]; then use_place=1; bench=odinplay; fi
use_fixed_guard=0
if [[ "$bench" == odinwatch ]]; then use_fixed_guard=1; bench=odinplay; fi
use_linear_store=0
if [[ "$bench" == odinlinear ]]; then use_linear_store=1; bench=odinincrement; fi
use_increment=0
if [[ "$bench" == odinincrement ]]; then use_increment=1; bench=odinplay; fi
use_public=0
if [[ "$bench" == publicplay ]]; then use_public=1; bench=odinplay; fi
use_fixed=0
if [[ "$bench" == odinplay ]]; then use_fixed=1; bench=vectorplay; fi
use_vector=0
if [[ "$bench" == vectorplay ]]; then use_vector=1; bench=zwriteplay; fi
use_zwrite=0
if [[ "$bench" == zwriteplay ]]; then use_zwrite=1; bench=depth8play; fi
use_depth8=0
if [[ "$bench" == depth8play ]]; then use_depth8=1; bench=loads8play; fi
use_loads8=0
if [[ "$bench" == loads8play ]]; then use_loads8=1; bench=eightplay; fi
use_retry=0
if [[ "$bench" == retryplay ]]; then use_retry=1; bench=breaksplay; fi
use_resident=0
if [[ "$bench" == residentplay ]]; then use_resident=1; bench=breaksplay; fi
use_ahead=0
if [[ "$bench" == aheadplay ]]; then use_ahead=1; bench=breaksplay; fi
use_ready=0
if [[ "$bench" == readyindexplay ]]; then use_ready=1; bench=hotindexplay; fi
use_hotindex=0
if [[ "$bench" == hotindexplay ]]; then use_hotindex=1; bench=edgesplay; fi
use_screen=0
if [[ "$bench" == screenplay ]]; then use_screen=1; bench=displayplay; fi
use_display=0
if [[ "$bench" == displayplay ]]; then use_display=1; bench=edgesplay; fi
use_edges=0
if [[ "$bench" == edgesplay ]]; then use_edges=1; bench=breaksplay; fi
use_breaks=0
if [[ "$bench" == breaksplay ]]; then use_breaks=1; bench=eightplay; fi
use_eight=0
if [[ "$bench" == eightplay ]]; then use_eight=1; bench=focusplay; fi
use_hold=0
if [[ "$bench" == holdplay ]]; then use_hold=1; bench=aliasplay; fi
use_guard_lite=0
if [[ "$bench" == guardliteplay ]]; then use_guard_lite=1; bench=guardplay; fi
use_guard=0
if [[ "$bench" == guardplay ]]; then use_guard=1; bench=neighboursplay; fi
use_neighbours=0
if [[ "$bench" == neighboursplay ]]; then use_neighbours=1; bench=aliasplay; fi
use_alias=0
if [[ "$use_fixed_guard" == 1 ]]; then
    use_alias=1; use_neighbours=1; use_guard=1; use_guard_lite=1
fi
if [[ "$bench" == aliasplay ]]; then use_alias=1; bench=focusplay; fi
use_focus=0
if [[ "$bench" == focusplay ]]; then use_focus=1; bench=pageplay; fi
use_pages=0
if [[ "$bench" == pageplay ]]; then use_pages=1; bench=rangeplay; fi
use_range=0
if [[ "$bench" == rangeplay ]]; then use_range=1; bench=multiplay; fi
use_draw=0
if [[ "$bench" == drawplay ]]; then use_draw=1; bench=multiplay; fi
use_multi=0
if [[ "$bench" == multiplay ]]; then use_multi=1; bench=rgbaplay; fi
use_rgba=0
if [[ "$bench" == rgbaplay ]]; then use_rgba=1; bench=fusedplay; fi
use_play=0
if [[ "$bench" == fusedplay ]]; then use_play=1; bench=fused30; fi
use_fused=0
if [[ "$bench" == fused30 ]]; then use_fused=1; bench=wide30; fi
use_resolve_trace=0
if [[ "$bench" == resolve30 ]]; then use_resolve_trace=1; bench=wide30; fi
use_wide_image=0
if [[ "$bench" == wide30 ]]; then use_wide_image=1; bench=direct30; fi
use_direct_image=0
if [[ "$bench" == direct30 ]]; then use_direct_image=1; bench=gaps30; fi
use_loaders=0
if [[ "$bench" == loader30 ]]; then use_loaders=1; bench=gaps30; fi
use_texture_probe=0
if [[ "$bench" == texture30 ]]; then use_texture_probe=1; bench=gaps30; fi
use_gaps=0
if [[ "$bench" == gaps30 ]]; then use_gaps=1; bench=matrix30; fi
use_matrix=0
if [[ "$bench" == matrix30 ]]; then
    use_matrix=1
    use_slices=1
    use_passmap=1
    bench=index30
fi
if [[ "$bench" == index30 ]]; then use_index=1; bench=route30; fi
use_origins=0
if [[ "$bench" == origins30 ]]; then use_origins=1; bench=route30; fi
use_route=0
if [[ "$bench" == route30 ]]; then
    use_linear=1
    use_route=1
    bench=gpu30
fi
if [[ "$bench" == linear30 ]]; then
    use_linear=1
    bench=passmap30
fi
use_signs=0
if [[ "$bench" == signs30 ]]; then
    use_signs=1
    bench=passmap30
fi
if [[ "$bench" == shaderdump30 || "$bench" == shaderopt30 ]]; then
    if [[ "$bench" == shaderdump30 ]]; then
        cp "$root/05-investigations/I-023-dump.h" "$runtime/src/graphics/harbour_shader.h"
    else
        cp "$root/.local/shader/optimized.h" "$runtime/src/graphics/harbour_shader.h"
    fi
    git -C "$runtime" apply "$shader_patch"
    bench=passmap30
fi
if [[ "$bench" == areamap30 ]]; then
    use_area=1
    bench=passmap30
fi
if [[ "$bench" == passmap30 ]]; then
    use_passmap=1
    bench=slicepass30
fi
if [[ "$bench" == group8pass30 ]]; then
    git -C "$runtime" apply "$group_patch"
    bench=slicepass30
fi
if [[ "$bench" == slicepass30 ]]; then
    use_slices=1
    bench=uploadpass30
fi
if [[ "$bench" == driverpass30 ]]; then
    bash _tools/driver_inputs.sh --lab
    use_driver=1
    bench=uploadpass30
fi
case "$bench" in
    ""|baseline|readback|query|paired|cap30|sample|check30|phases30|maps30|lookup30|width30|submit30|reset30|bind30|pass30|checkpass30|gpu30|gpupass30|paint30|paintpass30|two30|twopass30|uploadpass30|narrowpass30) ;;
    *) echo "Unknown HARBOUR_BENCH variant" >&2; exit 2 ;;
esac
# check30 exercises normal timing code with only the in-process cap override.
lookup="$root/02-recomp/maps-lookup.patch"
switch="$root/05-investigations/I-009-switch.patch"
maps="$root/05-investigations/I-009-maps.patch"
for candidate in "$switch" "$maps"; do
    if git -C "$runtime" apply --reverse --check "$candidate" 2>/dev/null; then
        git -C "$runtime" apply --reverse "$candidate"
    fi
done
use_narrow=0
if [[ "$bench" == narrowpass30 ]]; then
    use_narrow=1
    bench=uploadpass30
fi
use_two=0
if [[ "$bench" == uploadpass30 ]]; then
    use_two=1
    bench=gpupass30
fi
if [[ "$bench" == two30 || "$bench" == twopass30 ]]; then
    use_two=1
    if [[ "$bench" == two30 ]]; then bench=check30; else bench=checkpass30; fi
fi
use_paint=0
if [[ "$bench" == paint30 || "$bench" == paintpass30 ]]; then
    use_paint=1
    if [[ "$bench" == paint30 ]]; then bench=check30; else bench=checkpass30; fi
fi
use_gpu=0
if [[ "$bench" == gpu30 || "$bench" == gpupass30 ]]; then
    use_gpu=1
    if [[ "$bench" == gpu30 ]]; then bench=check30; else bench=checkpass30; fi
fi
use_pass=0
if [[ "$bench" == pass30 ]]; then
    use_pass=1
    bench=submit30
elif [[ "$bench" == checkpass30 ]]; then
    use_pass=1
    bench=check30
fi
use_width=0
use_detail=0
use_reset=0
use_bind=0
if [[ "$bench" == bind30 ]]; then
    use_bind=1
    bench=submit30
fi
if [[ "$bench" == reset30 ]]; then
    use_reset=1
    bench=submit30
fi
if [[ "$bench" == submit30 ]]; then
    use_detail=1
    bench=phases30
fi
if [[ "$bench" == maps30 ]]; then
    # The maps diagnostic measures the original full-snapshot path.
    if git -C "$runtime" apply --reverse --check "$lookup" 2>/dev/null; then
        git -C "$runtime" apply --reverse "$lookup"
    fi
    git -C "$runtime" apply "$maps"
    bench=phases30
else
    if ! git -C "$runtime" apply --reverse --check "$lookup" 2>/dev/null; then
        git -C "$runtime" apply "$lookup"
    fi
    if [[ "$bench" == lookup30 ]]; then
        git -C "$runtime" apply "$switch"
        bench=phases30
    elif [[ "$bench" == width30 ]]; then
        use_width=1
        bench=phases30
    fi
fi
host_variant="$bench"
width="$root/05-investigations/I-009-width.patch"
if git -C "$runtime" apply --reverse --check "$width" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$width"
fi
phases="$root/05-investigations/I-009-phases.patch"
if git -C "$runtime" apply --reverse --check "$phases" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$phases"
fi
if [[ "$bench" == phases30 ]]; then host_variant=cap30; fi
if [[ "$bench" == check30 ]]; then
    host_variant=cap30
    bench=""
fi
# Manual development sessions use the launcher choice, including the 30 FPS default.
if [[ "$use_play" == 1 ]]; then host_variant=""; fi
for variant in sample cap30; do
    candidate="$root/05-investigations/I-007-$variant.patch"
    if git -C "$host" apply --reverse --check "$candidate" 2>/dev/null; then
        git -C "$host" apply --reverse "$candidate"
    fi
    git -C "$host" apply --check "$candidate"
    if [[ "$host_variant" == "$variant" ]]; then
        git -C "$host" apply "$candidate"
    fi
done
if [[ "$use_pass" == 1 ]]; then git -C "$host" apply "$pass_patch"; fi
events="$root/02-recomp/android-event-wait.patch"
if ! git -C "$runtime" apply --reverse --check "$events" 2>/dev/null; then
    git -C "$runtime" apply "$events"
fi
watch="$root/02-recomp/write-watch.patch"
pair="$root/05-investigations/I-007-paired.patch"
if git -C "$runtime" apply --reverse --check "$pair" 2>/dev/null; then
    git -C "$runtime" apply --reverse "$pair"
fi
if ! git -C "$runtime" apply --reverse --check "$watch" 2>/dev/null; then
    git -C "$runtime" apply "$watch"
fi
if [[ "$bench" == paired ]]; then
    git -C "$runtime" apply "$pair"
fi
for variant in readback query; do
    candidate="$root/05-investigations/I-005-$variant.patch"
    if git -C "$runtime" apply --reverse --check "$candidate" 2>/dev/null; then
        git -C "$runtime" apply --reverse "$candidate"
    fi
done
trace="$root/02-recomp/frame-cost.patch"
if ! git -C "$runtime" apply --reverse --check "$trace" 2>/dev/null; then
    git -C "$runtime" apply "$trace"
fi
for variant in readback query; do
    git -C "$runtime" apply --check "$root/05-investigations/I-005-$variant.patch"
done
if [[ "$bench" == readback || "$bench" == query ]]; then
    git -C "$runtime" apply "$root/05-investigations/I-005-$bench.patch"
fi
if [[ "$bench" == phases30 ]]; then
    git -C "$runtime" apply "$phases"
    if [[ "$use_detail" == 1 ]]; then
        git -C "$runtime" apply "$detail"
        if [[ "$use_bind" == 1 ]]; then git -C "$runtime" apply "$bind"; fi
        if [[ "$use_reset" == 1 ]]; then
            git -C "$runtime" apply "$reset"
            cp "$root/05-investigations/I-010-reset.h" "$runtime/include/rex/graphics/vulkan/harbour_reset.h"
        fi
        cp "$root/05-investigations/I-010-submit.h" "$runtime/src/graphics/harbour_submit.h"
    fi
    if [[ "$use_width" == 1 ]]; then git -C "$runtime" apply "$width"; fi
fi
if [[ "$use_gpu" == 1 ]]; then
    cp "$root/05-investigations/I-011-gpu.h" "$runtime/src/graphics/harbour_gpu.h"
    if [[ "$use_slices" == 1 ]]; then
        cp "$root/05-investigations/I-018-pairs.h" "$runtime/src/graphics/harbour_pairs.h"
        cp "$root/05-investigations/I-016-slices.h" "$runtime/src/graphics/harbour_slices.h"
        { echo '#define HARBOUR_SLICES 1'; cat "$root/05-investigations/I-011-gpu.h"; } > "$runtime/src/graphics/harbour_gpu.h"
        git -C "$runtime" apply "$slices"
        git -C "$runtime" apply "$dispatch"
        if [[ "$use_passmap" == 1 ]]; then
            cp "$root/05-investigations/I-020-pass.h" "$runtime/src/graphics/harbour_pairs.h"
            { echo '#define HARBOUR_PASSMAP 1'; echo '#define HARBOUR_SLICES 1'; cat "$root/05-investigations/I-011-gpu.h"; } > "$runtime/src/graphics/harbour_gpu.h"
            git -C "$runtime" apply "$passmap"
        fi
    fi
    git -C "$runtime" apply "$gpu_probe"
fi
git -C "$runtime" apply "$counter"
if [[ "$use_two" == 1 ]]; then git -C "$runtime" apply "$two"; fi
if [[ "$use_paint" == 1 ]]; then git -C "$runtime" apply "$paint"; fi
cp "$root/02-recomp/src/harbour_handoff.h" "$runtime/src/ui/"
git -C "$runtime" apply "$handoff"
if [[ "$use_narrow" == 1 ]]; then git -C "$runtime" apply "$narrow"; fi
if [[ "$use_area" == 1 ]]; then git -C "$runtime" apply "$area_patch"; fi
header="$runtime/src/graphics/harbour_cost.h"
{
    if [[ "$use_public" == 1 ]]; then echo '#define HARBOUR_PUBLIC 1'; fi
    printf '#define HARBOUR_BENCH "%s"\n' "$bench"
    if [[ "$use_detail" == 1 ]]; then echo '#define HARBOUR_SUBMIT 1'; fi
    cat "$root/02-recomp/src/harbour_cost.h"
} > "$header.new"
if ! cmp -s "$header" "$header.new"; then
    mv "$header.new" "$header"
else
    rm "$header.new"
fi
if [[ "$use_driver" == 1 ]]; then
    git -C "$host" apply "$driver_host"
    git -C "$runtime" apply "$driver_sdk"
fi
git -C "$runtime" apply "$readout"
if [[ "$use_index" == 1 ]]; then
    {
        echo '#define HARBOUR_INDEX 1'
        if [[ "$use_matrix" == 1 ]]; then
            echo '#define HARBOUR_PASSMAP 1'
            echo '#define HARBOUR_SLICES 1'
            echo '#define HARBOUR_MATRIX 1'
            if [[ "$use_pages" == 1 ]]; then echo '#define HARBOUR_PAGES 1'; fi
            if [[ "$use_range" == 1 ]]; then echo '#define HARBOUR_RANGE 1'; fi
            if [[ "$use_draw" == 1 ]]; then echo '#define HARBOUR_DRAW_CPU 1'; fi
            if [[ "$use_multi" == 1 ]]; then echo '#define HARBOUR_MULTI 1'; fi
            if [[ "$use_rgba" == 1 ]]; then echo '#define HARBOUR_RGBA 1'; fi
            if [[ "$use_fused" == 1 ]]; then echo '#define HARBOUR_FUSED 1'; fi
            if [[ "$use_wide_image" == 1 ]]; then echo '#define HARBOUR_WIDE_IMAGE 1'; fi
            if [[ "$use_direct_image" == 1 ]]; then echo '#define HARBOUR_DIRECT_IMAGE 1'; fi
            if [[ "$use_loaders" == 1 ]]; then echo '#define HARBOUR_LOADERS 1'; fi
            if [[ "$use_texture_probe" == 1 || "$use_loads8" == 1 ]]; then echo '#define HARBOUR_TEXTURE 1'; fi
            if [[ "$use_merge" == 1 ]]; then echo '#define HARBOUR_MERGE 1'; fi
            if [[ "$use_fetch_bounds" == 1 ]]; then echo '#define HARBOUR_FETCH_BOUNDS 1'; fi
            if [[ "$use_packet" == 1 ]]; then echo '#define HARBOUR_PACKET 1'; fi
            if [[ "$use_overlap" == 1 ]]; then echo '#define HARBOUR_OVERLAP 1'; fi
            if [[ "$use_late" == 1 ]]; then echo '#define HARBOUR_LATE 1'; fi
            if [[ "$use_rank9" == 1 ]]; then echo '#define HARBOUR_RANK9 1'; fi
            if [[ "$use_poll" == 1 ]]; then echo '#define HARBOUR_POLL 1'; fi
            if [[ "$use_place" == 2 ]]; then
                echo '#define HARBOUR_PLACE 1'
                cat "$root/05-investigations/I-091-response.h"
            elif [[ "$use_place" == 1 ]]; then
                echo '#define HARBOUR_PLACE 1'
                cat "$root/05-investigations/I-086-placement.h"
            fi
            if [[ "$use_fixed" == 1 ]]; then echo '#define HARBOUR_FIXED_PLAY 1'; fi
            if [[ "$use_linear_store" == 1 ]]; then echo '#define HARBOUR_LINEAR_STORE 1'; fi
            if [[ "$use_vector" == 1 ]]; then echo '#define HARBOUR_VECTOR 1'; fi
            if [[ "$use_seven" == 1 ]]; then echo '#define HARBOUR_SEVEN 1'; fi
            if [[ "$use_nine" == 1 ]]; then echo '#define HARBOUR_NINE 1'; fi
            if [[ "$use_wait" == 1 ]]; then echo '#define HARBOUR_WAIT 1'; fi
            if [[ "$use_depth8" == 1 ]]; then echo '#define HARBOUR_DEPTH8 1'; fi
            if [[ "$use_retry" == 1 ]]; then echo '#define HARBOUR_RETRY 1'; fi
            if [[ "$use_resident" == 1 ]]; then echo '#define HARBOUR_RESIDENT 1'; fi
            if [[ "$use_ahead" == 1 ]]; then echo '#define HARBOUR_AHEAD 1'; fi
            if [[ "$use_ready" == 1 ]]; then echo '#define HARBOUR_READY_INDEX 1'; fi
            if [[ "$use_screen" == 1 ]]; then echo '#define HARBOUR_SCREEN 1'; fi
            if [[ "$use_display" == 1 ]]; then echo '#define HARBOUR_DISPLAY 1'; fi
            if [[ "$use_edges" == 1 ]]; then echo '#define HARBOUR_EDGES 1'; fi
            if [[ "$use_breaks" == 1 ]]; then echo '#define HARBOUR_BREAKS 1'; fi
            if [[ "$use_alias" == 1 ]]; then echo '#define HARBOUR_ALIAS 1'; fi
            if [[ "$use_focus" == 1 ]]; then echo '#define HARBOUR_FOCUS 1'
            elif [[ "$use_gaps" == 1 ]]; then echo '#define HARBOUR_GAPS 1'; fi
        fi
        cat "$root/05-investigations/I-011-gpu.h"
    } > "$runtime/src/graphics/harbour_gpu.h"
    git -C "$runtime" apply "$index_patch"
    if [[ "$use_gaps" == 1 ]]; then
        if [[ "$use_focus" == 0 ]]; then
            cp "$root/05-investigations/I-032-gaps.h" "$runtime/src/graphics/harbour_pairs.h"
            git -C "$runtime" apply "$gap_patch"
        fi
        if [[ "$use_loaders" == 1 ]]; then
            python3 -B _tools/generate_texture_loaders.py \
                "$ANDROID_HOME/ndk/28.2.13676358/shader-tools/darwin-x86_64" \
                "$runtime/src/graphics/harbour_loaders.h"
            git -C "$runtime" apply "$loader_patch"
        fi
        if [[ "$use_direct_image" == 1 ]]; then
            python3 -B _tools/generate_direct_loader.py \
                "$ANDROID_HOME/ndk/28.2.13676358/shader-tools/darwin-x86_64" \
                "$runtime/src/graphics/harbour_direct32.h"
            git -C "$runtime" apply "$direct_patch"
            if [[ "$use_wide_image" == 1 ]]; then
                python3 -B _tools/generate_direct64.py \
                    "$ANDROID_HOME/ndk/28.2.13676358/shader-tools/darwin-x86_64" \
                    "$runtime/src/graphics/harbour_direct64.h"
                git -C "$runtime" apply "$wide_patch"
                if [[ "$use_fused" == 1 ]]; then
                    shader_tools="$ANDROID_HOME/ndk/28.2.13676358/shader-tools/darwin-x86_64"
                    build_resolve_shader() {
                        local source="$1" name="$2" binary="$root/.local/$2.spv"
                        shift 2
                        "$shader_tools/glslc" --target-env=vulkan1.0 -O "$@" \
                            "$root/05-investigations/$source" -o "$binary"
                        "$shader_tools/spirv-val" --target-env vulkan1.0 "$binary"
                        python3 - "$binary" "$name" >"$runtime/src/graphics/harbour_$name.h" <<'PYSHADER'
import struct, sys
from pathlib import Path
print("#pragma once")
print("#include <stdint.h>")
print("inline constexpr uint32_t harbour_" + sys.argv[2] + "[] = {")
for word, in struct.iter_unpack("<I", Path(sys.argv[1]).read_bytes()):
    print(f"  0x{word:08x},")
print("};")
PYSHADER
                    }
                    build_resolve_shader I-038-lighting.comp lighting
                    git -C "$runtime" apply "$fused_patch"
                    if [[ "$use_rgba" == 1 ]]; then
                        git -C "$runtime" apply "$rgba_patch"
                        if [[ "$use_multi" == 1 ]]; then
                            build_resolve_shader I-039-rgba8.comp rgba -DHARBOUR_MULTI
                            git -C "$runtime" apply "$multi_patch"
                        else
                            build_resolve_shader I-039-rgba8.comp rgba
                        fi
                    fi
                fi
                if [[ "$use_resolve_trace" == 1 ]]; then
                    cp "$root/05-investigations/I-037-resolve.h" "$runtime/src/graphics/harbour_resolve.h"
                    git -C "$runtime" apply "$resolve_trace_patch"
                fi
            fi
        fi
        if [[ "$use_texture_probe" == 1 ]]; then
            cp "$root/05-investigations/I-033-texture.h" "$runtime/src/graphics/harbour_texture.h"
            git -C "$runtime" apply "$texture_probe"
        fi
    fi
fi
if [[ "$use_origins" == 1 ]]; then
    cp "$root/05-investigations/I-026-origins.h" "$runtime/src/graphics/harbour_origins.h"
    { echo '#define HARBOUR_ORIGINS 1'; cat "$root/05-investigations/I-011-gpu.h"; } > "$runtime/src/graphics/harbour_gpu.h"
    git -C "$runtime" apply "$origins_patch"
fi
if [[ "$use_route" == 1 && "$use_public" == 0 ]]; then git -C "$runtime" apply "$route_patch"; fi
if [[ "$use_linear" == 1 ]]; then git -C "$runtime" apply "$linear_patch"; fi
if [[ "$use_play" == 1 ]]; then git -C "$runtime" apply "$play_patch"; fi
if [[ "$use_range" == 1 ]]; then git -C "$runtime" apply "$range_patch"; fi
if [[ "$use_pages" == 1 ]]; then git -C "$runtime" apply "$page_patch"; fi
if [[ "$use_focus" == 1 ]]; then git -C "$runtime" apply "$focus_patch"; fi
if [[ "$use_eight" == 1 ]]; then
    cp "$root/05-investigations/I-049-eight.h" "$runtime/src/graphics/harbour_pairs.h"
    git -C "$runtime" apply "$eight_patch"
    if [[ "$use_loads8" == 1 ]]; then
        cp "$root/05-investigations/I-033-texture.h" "$runtime/src/graphics/harbour_texture.h"
        cp "$root/05-investigations/I-054-loads.h" "$runtime/src/graphics/harbour_loads.h"
        git -C "$runtime" apply --exclude=src/graphics/vulkan/texture_cache.cpp "$watch8_patch"
        git -C "$runtime" apply "$loads8_patch"
        if [[ "$use_depth8" == 1 ]]; then
            python3 -B _tools/generate_direct_loader.py --depth \
                "$ANDROID_HOME/ndk/28.2.13676358/shader-tools/darwin-x86_64" \
                "$runtime/src/graphics/harbour_direct_depth.h"
            git -C "$runtime" apply "$depth8_patch"
            if [[ "$use_zwrite" == 1 ]]; then
                build_resolve_shader I-056-depth.comp zwrite
                git -C "$runtime" apply "$zwrite_patch"
                if [[ "$use_vector" == 1 ]]; then
                    build_resolve_shader I-039-rgba8.comp vcolor -DHARBOUR_MULTI -DHARBOUR_VECTOR
                    build_resolve_shader I-056-depth.comp vdepth -DHARBOUR_VECTOR
                    git -C "$runtime" apply "$vector_patch"
                    if [[ "$use_fixed" == 1 ]]; then
                        git -C "$runtime" apply "$fixed_patch"
                        if [[ "$use_increment" == 1 ]]; then
                            git -C "$runtime" apply "$increment_patch"
                            if [[ "$use_linear_store" == 1 ]]; then
                                build_resolve_shader I-039-rgba8.comp lcolor -DHARBOUR_MULTI -DHARBOUR_VECTOR -DHARBOUR_LINEAR_STORE
                                build_resolve_shader I-056-depth.comp ldepth -DHARBOUR_VECTOR -DHARBOUR_LINEAR_STORE
                                git -C "$runtime" apply "$linear_store_patch"
                            fi
                        fi
                    fi
                fi
                if [[ "$use_texcheck" == 1 ]]; then
                    cp "$root/05-investigations/I-062-compare.h" "$runtime/src/graphics/harbour_compare.h"
                    cp "$root/05-investigations/I-062-readback.h" "$runtime/src/graphics/harbour_readback.h"
                    git -C "$runtime" apply "$texcheck_patch"
                fi
                if [[ "$use_wait" == 1 ]]; then
                    cp "$root/05-investigations/I-057-wait.h" "$runtime/src/graphics/harbour_wait.h"
                    git -C "$runtime" apply "$wait_patch"
                    if [[ "$use_poll" == 1 ]]; then
                        # The packet processor includes this header without harbour_gpu.h.
                        # Give every translation unit the same inline policy and counters.
                        { echo '#define HARBOUR_POLL 1'
                          cat "$root/05-investigations/I-057-wait.h" "$root/05-investigations/I-087-poll.h"
                        } > "$runtime/src/graphics/harbour_wait.h"
                        git -C "$runtime" apply "$poll_patch"
                        git -C "$runtime" apply "$poll_lock_patch"
                        cp "$root/05-investigations/I-088-owner.h" "$runtime/src/harbour_owner.h"
                        git -C "$runtime" apply "$owner_patch"
                        git -C "$runtime" apply "$bridge_patch"
                        git -C "$runtime" apply "$gaps_patch"
                    fi
                fi
            fi
        fi
    fi
    if [[ "$use_late" == 1 ]]; then
        cp "$root/05-investigations/I-065-ready.h" "$runtime/src/graphics/harbour_ready.h"
        git -C "$runtime" apply "$late_patch"
        if [[ "$use_overlap" == 1 ]]; then
            cp "$root/05-investigations/I-074-overlap.h" "$runtime/src/graphics/harbour_overlap.h"
            git -C "$runtime" apply "$overlap_patch"
            if [[ "$use_packet" == 1 ]]; then
                cp "$root/05-investigations/I-075-packet.h" "$runtime/include/rex/graphics/vulkan/harbour_packet.h"
                git -C "$runtime" apply "$packet_patch"
                if [[ "$use_fetch_bounds" == 1 ]]; then
                    cp "$root/05-investigations/I-076-fetch.h" "$runtime/src/graphics/harbour_fetch.h"
                    git -C "$runtime" apply "$fetch_bounds_patch"
                    if [[ "$use_merge" == 1 ]]; then
                        { echo '#define HARBOUR_MERGE_STREAM 1'; cat "$root/05-investigations/I-075-packet.h"; } > "$runtime/include/rex/graphics/vulkan/harbour_packet.h"
                        git -C "$runtime" apply "$merge_patch"
                    fi
                fi
            fi
        fi
    fi
    if [[ "$use_breaks" == 1 ]]; then
        cp "$root/05-investigations/I-050-breaks.h" "$runtime/src/graphics/harbour_breaks.h"
        git -C "$runtime" apply "$breaks_patch"
        if [[ "$use_edges" == 1 ]]; then
            if [[ "$use_hotindex" == 1 ]]; then git -C "$runtime" apply "$hotindex_patch"; fi
            if [[ "$use_ready" == 1 ]]; then
                cp "$root/05-investigations/I-065-ready.h" "$runtime/src/graphics/harbour_ready.h"
                git -C "$runtime" apply "$ready_patch"
            fi
            if [[ "$use_display" == 1 ]]; then
                python3 -B _tools/generate_direct_loader.py --display "$shader_tools" "$runtime/src/graphics/harbour_display32.h"
                git -C "$runtime" apply "$display_patch"
                if [[ "$use_screen" == 1 ]]; then
                    build_resolve_shader I-039-rgba8.comp screen -DHARBOUR_MULTI -DHARBOUR_DISPLAY_WRITE
                    git -C "$runtime" apply "$screen_patch"
                fi
            fi
            cp "$root/05-investigations/I-063-pairs.h" "$runtime/src/graphics/harbour_pairs.h"
        fi
        if [[ "$use_retry" == 1 ]]; then git -C "$runtime" apply "$retry_patch"; fi
        if [[ "$use_resident" == 1 ]]; then
            cp "$root/05-investigations/I-052-resident.h" "$runtime/include/rex/graphics/harbour_resident.h"
            git -C "$runtime" apply "$resident_patch"
        fi
        if [[ "$use_ahead" == 1 ]]; then
            cp "$root/05-investigations/I-051-ahead.h" "$runtime/src/graphics/harbour_ahead.h"
            git -C "$runtime" apply "$ahead_patch"
        fi
    fi
fi
if [[ "$use_alias" == 1 ]]; then
    if [[ "$use_neighbours" == 1 ]]; then
        { if [[ "$use_fixed_guard" == 1 ]]; then echo '#define HARBOUR_FIXED_GUARD 1'; fi
          if [[ "$use_guard_lite" == 1 ]]; then echo '#define HARBOUR_GUARD_LITE 1'; fi
          if [[ "$use_guard" == 1 ]]; then echo '#define HARBOUR_GUARD 1'; fi
          echo '#define HARBOUR_NEIGHBOURS 1'; cat "$root/05-investigations/I-048-alias.h"; } > "$runtime/src/harbour_alias.h"
    else
        cp "$root/05-investigations/I-048-alias.h" "$runtime/src/harbour_alias.h"
    fi
    git -C "$runtime" apply "$alias_patch"
    if [[ "$use_neighbours" == 1 ]]; then git -C "$runtime" apply "$neighbours_patch"; fi
    if [[ "$use_fixed_guard" == 1 ]]; then
        git -C "$runtime" apply --include=src/system/xmemory.cpp "$guard_patch"
    elif [[ "$use_guard" == 1 ]]; then
        git -C "$runtime" apply "$guard_patch"
    fi
    if [[ "$use_hold" == 1 ]]; then git -C "$runtime" apply "$hold_patch"; fi
fi
if [[ "$use_draw" == 1 ]]; then git -C "$runtime" apply "$draw_patch"; fi
if [[ "$use_signs" == 1 ]]; then
    cp "$root/05-investigations/I-024-signs.h" "$runtime/src/graphics/harbour_signs.h"
    git -C "$runtime" apply "$sign_patch"
fi
if [[ "$use_public" == 1 ]]; then git -C "$runtime" apply "$public_patch"; fi
ndk=$ANDROID_HOME/ndk/28.2.13676358
cmake -G Ninja -S .local/host/android/app/src/main/cpp -B .local/arm64 \
 -DCMAKE_TOOLCHAIN_FILE="$ndk"/build/cmake/android.toolchain.cmake \
 -DCMAKE_C_FLAGS="-ffile-prefix-map=$HOME=/build" -DCMAKE_CXX_FLAGS="-ffile-prefix-map=$HOME=/build" \
 -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-28 \
 -DANDROID_STL=c++_shared -DCMAKE_BUILD_TYPE=Release -DREXSDK_DIR="$PWD/.local/runtime" \
 -DREX_PORT_DIR="$PWD/02-recomp" -DREX_APP_NAME=harbour -DADRENOTOOLS_DIR="$driver_dir"
cmake --build .local/arm64 --target main -j 10

libs=$android/app/src/main/jniLibs/arm64-v8a
mkdir -p "$libs" "$android/app/src/main/assets/licenses"
cp "$runtime/LICENSE" "$android/app/src/main/assets/licenses/rexglue.txt"
cp "$root/01-launcher/LICENSE" "$android/app/src/main/assets/licenses/rexauto.txt"
cp "$runtime/thirdparty/sdl3/LICENSE.txt" "$android/app/src/main/assets/licenses/sdl3.txt"
cp "$driver_dir/LICENSE" "$android/app/src/main/assets/licenses/libadrenotools.txt"
cp "$driver_dir/lib/linkernsbypass/LICENSE" "$android/app/src/main/assets/licenses/liblinkernsbypass.txt"
if [[ "$use_driver" == 1 ]]; then
    cp .local/driver-lab/libvulkan_freedreno.so "$libs/"
fi
cp .local/arm64/adrenotools/libadrenotools.so "$libs/"
for name in main_hook hook_impl file_redirect_hook gsl_alloc_hook; do
    cp ".local/arm64/adrenotools/src/hook/lib$name.so" "$libs/"
done
cp .local/arm64/libmain.so "$libs/"
cp "$runtime/out/android-arm64/librexruntime.so" "$runtime/out/android-arm64/librexgpu-xenos.so" "$libs/"
cp "$ndk/toolchains/llvm/prebuilt/darwin-x86_64/sysroot/usr/lib/aarch64-linux-android/libc++_shared.so" "$libs/"
cd "$android"
bash gradlew --max-workers=8 -PrexVersionName=0.0.2 -PrexVersionCode=2 -PrexName=harbour -PrexTitle="Sleeping Dogs" -PrexTitleId=53510811 \
    -PrexPortDir="$root/02-recomp" -PrexSdkDir="$runtime" :app:assembleRelease
variant=managed
if [[ "$use_driver" == 1 ]]; then variant=driverpass30; fi
python3 -B "$root/_tools/driver_check.py" app/build/outputs/apk/release/app-release.apk --variant "$variant"
