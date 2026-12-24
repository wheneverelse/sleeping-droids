#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
dest=.local/host/android/app/src/main
# Do not leave private driver payloads in subsequent launcher-only builds.
rm -f "$dest/jniLibs/arm64-v8a/libvulkan_freedreno.so"
cp -R 01-launcher/java/com "$dest/java/"
cp 01-launcher/AndroidManifest.xml "$dest/"
if [[ -d 01-launcher/res ]]; then cp -R 01-launcher/res/. "$dest/res/"; fi
# Bench variants are release-signed too. Keep this flag independent of signing.
diagnostic=false
if [[ -n "${HARBOUR_BENCH:-}" && "$HARBOUR_BENCH" != publicplay ]]; then diagnostic=true; fi
printf 'package com.rexauto.port;\nfinal class HarbourBuild { static final boolean DIAGNOSTIC = %s; }\n' \
    "$diagnostic" > "$dest/java/com/rexauto/port/HarbourBuild.java"
