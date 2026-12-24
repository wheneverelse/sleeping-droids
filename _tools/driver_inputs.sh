#!/bin/bash
# Only the private lab variant includes a driver. Source pins follow the host android_sdk.sh.
set -euo pipefail
mkdir -p .local/driver-lab
cd .local/driver-lab
fetch() {
    if [[ ! -f "$1" ]]; then
        curl -fsSL --retry 2 "$3" -o "$1.part"
        echo "$2  $1.part" | shasum -a 256 -c -
        mv "$1.part" "$1"
    fi
    echo "$2  $1" | shasum -a 256 -c -
}
fetch libadrenotools.tgz ceffce971676d4cfdf348a082df06fc92a1dca6d95bea892a480d63f200961cb \
  https://codeload.github.com/bylaws/libadrenotools/tar.gz/8fae8ce254dfc1344527e05301e43f37dea2df80
fetch liblinkernsbypass.tgz da1128c8aa771c4d24766b53a47822d0717baa5c536ca8491220402942b80638 \
  https://codeload.github.com/bylaws/liblinkernsbypass/tar.gz/aa3975893d83ef1bc84c321ec60c65fbf1287887
mkdir -p loader/lib/linkernsbypass
tar -xzf libadrenotools.tgz -C loader --strip-components=1
tar -xzf liblinkernsbypass.tgz -C loader/lib/linkernsbypass --strip-components=1
if [[ "${1:-}" == --lab ]]; then
fetch g.zip 72426427861cfe6c8f2f8f3cb66b4d6493f0923660ab8e9b7a5e7f65b1924df5 \
  https://github.com/portaps/Gungnir/releases/download/v0.04-Alpha/Gungnir_0.04-Alpha.zip
unzip -p g.zip libvulkan_freedreno.so > libvulkan_freedreno.so
fi
