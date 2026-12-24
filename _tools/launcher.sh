set -eu
cd "$(dirname "$0")/.."
if [[ -f .local/host/android/app/src/main/jniLibs/arm64-v8a/libvulkan_freedreno.so ]]; then
    echo "Driver lab native libraries staged. Run bash build.sh to restore the normal runtime." >&2
    exit 1
fi
bash _tools/stage.sh
root=$PWD
export ANDROID_HOME="$HOME/Library/Android/sdk"
export JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home"
cd .local/host/android
bash gradlew --max-workers=8 -PrexVersionName=0.0.2 -PrexVersionCode=2 -PrexName=harbour -PrexTitle="Sleeping Dogs" -PrexTitleId=53510811 -PrexPortDir="$root/02-recomp" -PrexSdkDir="$root/.local/runtime" :app:assembleRelease
python3 -B "$root/_tools/driver_check.py" app/build/outputs/apk/release/app-release.apk --variant managed
