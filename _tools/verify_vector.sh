#!/bin/bash
# Synthetic Vulkan checks for the SPIR-V emitted by vectorplay.
set -euo pipefail
cd "$(dirname "$0")/.."
out=.local/vector-check
mkdir -p "$out"
case "${2:-vector}" in
  vector) prefix=v;;
  linear) prefix=l;;
  *) echo 'Choose vector or linear.' >&2; exit 2;;
esac
ndk=${NDK:-${ANDROID_HOME:-$HOME/Library/Android/sdk}/ndk/28.2.13676358}
cxx="$ndk/toolchains/llvm/prebuilt/darwin-x86_64/bin/aarch64-linux-android29-clang++"
case "${1:-}" in
  build) ;;
  run)
    if adb shell pidof com.rexauto.port.harbour:game; then
      echo 'Stop the game before running synthetic checks.' >&2
      exit 1
    fi
    tmp=$(adb shell mktemp -d /data/local/tmp/harbour-vector.XXXXXXXX)
    [[ "$tmp" =~ ^/data/local/tmp/harbour-vector\.[a-zA-Z0-9]{8}$ ]]
    trap 'adb shell "rm -rf $tmp"' EXIT
    adb push ".local/${prefix}color.spv" ".local/${prefix}depth.spv" "$tmp/" >/dev/null
    ;;
  *) echo 'Use build or run.' >&2; exit 2;;
esac
for kind in rgba d24 d32; do
  for size in 600 352 704 960; do
    [[ $kind == rgba && $size == 960 ]] && continue
    case $kind in
      rgba) defs=(-DHARBOUR_VERIFY_RGBA8); shader=${prefix}color;;
      d24) defs=(-DHARBOUR_VERIFY_DEPTH -DHARBOUR_VERIFY_D24); shader=${prefix}depth;;
      d32) defs=(-DHARBOUR_VERIFY_DEPTH); shader=${prefix}depth;;
    esac
    binary="$kind-$size"
    if [[ $1 == build ]]; then
      "$cxx" -std=c++17 -O2 -static-libstdc++ -DHARBOUR_VERIFY_VECTOR \
        "-DHARBOUR_VERIFY_$size" "${defs[@]}" \
        -I.local/runtime/src/graphics/shaders/vulkan_spirv \
        05-investigations/I-038-verify.cpp -lvulkan -o "$out/$binary"
    else
      adb push "$out/$binary" "$tmp/check" >/dev/null
      printf '%s ' "$binary"
      adb shell "cd $tmp && chmod 700 check && ./check $shader.spv"
    fi
  done
done
