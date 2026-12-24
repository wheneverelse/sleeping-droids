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
# A diagnostic APK tests exactly one candidate. A normal rebuild always
# removes the candidate and returns tracing to the Android property.
bench=${HARBOUR_BENCH:-}
bash _tools/driver_inputs.sh
driver_dir="$root/.local/driver-lab/loader"
use_driver=0
use_slices=0
use_passmap=0
use_area=0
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
bash gradlew --max-workers=8 -PrexVersionName=0.0.1 -PrexVersionCode=1 -PrexName=harbour -PrexTitle="Sleeping Dogs" -PrexTitleId=53510811 \
    -PrexPortDir="$root/02-recomp" -PrexSdkDir="$runtime" :app:assembleRelease
variant=managed
if [[ "$use_driver" == 1 ]]; then variant=driverpass30; fi
python3 -B "$root/_tools/driver_check.py" app/build/outputs/apk/release/app-release.apk --variant "$variant"
