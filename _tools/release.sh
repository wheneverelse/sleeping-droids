#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
export JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
bt="$ANDROID_HOME/build-tools/35.0.0"
key="${SIGNING_DIR:?Set SIGNING_DIR to the absolute path of the private signing directory}"
dest="$root/.local/release"
mkdir -p "$dest"
out="$dest/SleepingDroids-0.0.2-2-arm64-v8a.apk"
# Stage fixed rendering without diagnostic controls or GPU queries.
HARBOUR_BENCH=publicplay bash build.sh
cd .local/host/android
bash gradlew -I "$root/01-launcher/public.gradle" --max-workers=8 -PrexVersionName=0.0.2 -PrexVersionCode=2 \
    -PrexName=harbour -PrexTitle="Sleeping Dogs" -PrexTitleId=53510811 \
    -PrexPortDir="$root/02-recomp" -PrexSdkDir="$root/.local/runtime" :app:assembleRelease
"$bt/apksigner" sign --ks "$key/release.p12" --ks-pass "file:$key/signing.pass" \
    --ks-key-alias sleeping-droids --out "$out" app/build/outputs/apk/release/app-release.apk
"$bt/apksigner" verify --verbose "$out"
"$bt/zipalign" -c -P 16 4 "$out"
python3 -B "$root/_tools/driver_check.py" "$out" --variant managed
python3 -B "$root/_tools/public_check.py" "$out"
shasum -a 256 "$out"
