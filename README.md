![Sleeping Droids - Hong Kong in the rain](01-launcher/res/drawable-nodpi/harbour.png)

# Sleeping Droids

An unofficial, experimental Android port of the Xbox 360 release of *Sleeping Dogs*. It uses static recompilation and Vulkan. Bring your own game files.

**[Download the Android APK](https://github.com/wheneverelse/sleeping-droids/releases/download/v0.0.1/SleepingDroids-0.0.1-1-arm64-v8a.apk)** · [Latest release](https://github.com/wheneverelse/sleeping-droids/releases/latest) · [Progress](05-investigations/progress.md) · [Known issues](04-issues/CONTEXT.md)

## First release · 0.0.1 (build 1)

The first test device is the **Odin 3 Portal, 16 GB**. The launcher supports ARM64 Android 9 or later and requires Vulkan 1.1. Compatibility on other devices is unverified. Expect frame drops, high GPU use and occasional lighting and texture errors. A full playthrough has yet to be verified.

Gameplay has reached the Follow Naz dock. A [30 FPS diagnostic run](05-investigations/I-023.md) there averaged about 29 FPS with roughly 81% GPU busy. This was a stationary test with experimental settings. See [driver comparisons](05-investigations/I-015.md), [shader experiments](05-investigations/I-024.md) and the [performance notes](knowledge/harbour-performance.md) for what helped and what remains open.

## Install and set up

1. Open [Releases](https://github.com/wheneverelse/sleeping-droids/releases) and expand **Assets** under the latest version. Download the file ending in **.apk**. GitHub's ZIP and tar.gz links contain source code.
2. Open the APK on your handheld and follow Android's installation prompts.
3. In **Game files**, choose your Xbox 360 ISO or the full extracted folder. Unpack RAR archives first. Use the original **disc 76B40B17, version 0.0.0.10**. PC, Definitive Edition and updated executables are unsupported.
4. Confirm the import and wait for the green **Game verified** badge. Tap it for details, then open **Play**.

### Required game files

Keep the complete disc layout. The launcher checks the SHA-256 of `default.xex`, the presence of the `data/` directory and nonempty `.big` and `.bix` pairs for each of the following names.

```text
Game          Global        SeekFreeBoot
UI            Animation     AnimationNIS
Characters    CharactersHD  Vehicles
```

The check covers the executable and required layout. It cannot detect every damaged asset. Keep the original dump and your saves backed up.

## Play

On a controller use L1 and R1 for tabs, A to select and B to go back.

Display defaults to 30 FPS and saves your choice of 30 FPS, 60 FPS or Uncapped automatically. Back during play opens Quick controls. At the 30 FPS cap, the HUD displays 29.9 through 30.9 as 30. Diagnostic measurements keep the original readings. A performance report contains diagnostics only. A report cannot restore progress.

## Crash reports

After a detected game crash, choose **Review report** or **Later**. Reopen it from **Reports > Latest crash**. Save a text file locally or open a draft on the [public issue tracker](https://github.com/wheneverelse/sleeping-droids/issues). Opening the draft sends the displayed summary to GitHub. Add the scene and steps before posting. Keep raw logs, personal details, saves and game files private.

## Graphics drivers

The **Drivers** tab starts on System. Import a trusted ARM64 Vulkan driver ZIP on a supported Adreno device, then choose **Use driver** to switch on the next launch. Importing alone leaves the selection unchanged. **Details** shows the stored pack and any measured recommendation. **Remove** deletes the app copy only. If the game fails to open, choose **Use system** before trying again. Driver packs run native code inside the app.

Back opens Quick controls. **Show stats** displays temperatures, the active Vulkan driver, device memory and recent graphs. Tap either panel to collapse. See the [driver tests](05-investigations/I-015.md) for the experimental rendering conditions.

## Build locally

On Apple Silicon use Android Studio with its bundled JBR, Android SDK 35, NDK 28.2.13676358, CMake, Ninja and Git. Place the extracted game under .local/game with default.xex at its root. See [recomp checks](02-recomp/CONTEXT.md).

Run from the workspace root.

```sh
bash build.sh
adb install -r .local/host/android/app/build/outputs/apk/release/app-release.apk
```

The build retrieves pinned dependencies and packages a locally debug-signed release. Use the same signing key to update an existing installation. The public APK uses a separate package and signing key. Saves and settings stay in each installation. After a full build use `bash _tools/launcher.sh` for Java and resource changes only.

See [the workspace map and report workflow](CONTEXT.md). Layout follows [ICM Architect](https://github.com/RinDig/icm-architect). Launcher code derives from [Rexauto](https://github.com/Player124413/rexauto) under its [MIT license](01-launcher/LICENSE). The runtime is [ReXGlue](https://github.com/rexglue/rexglue-sdk) with [ReXGlue and Xenia notices](02-recomp/LICENSE.ReXGlue).

## Inspect launch settings

Open Display and choose Advanced runtime options. Paste multiple lines or use Add line, then Save options. In the running game press Back and choose Runtime options. The first section compares overrides with values captured after native initialization. Entries marked Not detected have no matching registered value in the capture. Changes apply at the next launch.
