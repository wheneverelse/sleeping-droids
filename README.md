![Sleeping Droids - Hong Kong in the rain](01-launcher/res/drawable-nodpi/harbour.png)

# Sleeping Droids

An unofficial, experimental Android port of the Xbox 360 release of *Sleeping Dogs*. It uses static recompilation and Vulkan. Bring your own game files.

**[Download the Android APK](https://github.com/wheneverelse/sleeping-droids/releases/download/v0.0.2/SleepingDroids-0.0.2-2-arm64-v8a.apk)** · [Latest release](https://github.com/wheneverelse/sleeping-droids/releases/latest) · [Progress](05-investigations/progress.md) · [Known issues](04-issues/CONTEXT.md)

## Android · 0.0.2 (build 2)

The first test device is the **Odin 3 Portal, 16 GB**. The launcher supports ARM64 Android 9 or later and requires Vulkan 1.1. Compatibility on other devices is unverified. Expect frame drops, high GPU use and occasional lighting and texture errors. A full playthrough has yet to be verified.

Install over 0.0.1 to keep your settings. The default cap is **30 FPS**. New installations start on the System driver. The app remembers your selection. On Adreno 830 with the tested Turnip version (Gungnir 0.04 Alpha), it enables [faster colour and depth processing](05-investigations/I-082.md). [Drivers](#graphics-drivers) are installed separately.

## From 0.52 to 28.22 FPS at the dock

An early build took nearly two seconds to show each new frame at the Follow Naz dock. Tracking memory writes more efficiently brought it to **about 6 FPS**. The next breakthrough came from looking up only the memory region the game needed. The typical wait fell from **53 ms to 5 ms**, so the GPU spent less time waiting for work.

| Odin 3 Portal · stationary dock | FPS | GPU busy | Game CPU |
| --- | ---: | ---: | ---: |
| [First measured baseline](05-investigations/I-007.md) | 0.52 | N/A | N/A |
| [Memory tracking and idle CPU fixes](05-investigations/I-007.md) | 5.88 | 34.9% | 20.4% |
| [Targeted memory lookup](05-investigations/I-009.md) | 13.81 | 75.8% | 28.4% |
| [0.0.2 · System driver](05-investigations/I-092.md) | 14.02 | 75.0% | 27.4% |
| [0.0.2 · Gungnir 0.04 Alpha](05-investigations/I-092.md) | **28.22** | 79.3% | 29.7% |

These are separate runs. GPU busy is sampled and game CPU is averaged across eight cores. The last two rows use the same APK with different drivers and rendering paths. With Gungnir, the [opening averaged 20.61 FPS and a later cutscene 29.94 FPS](05-investigations/I-092.md). Smoother frame delivery and lower GPU load are still in progress.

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
HARBOUR_BENCH=publicplay bash build.sh
adb install -r .local/host/android/app/build/outputs/apk/release/app-release.apk
```

The build retrieves pinned dependencies and packages a locally debug-signed release. Use the same signing key to update an existing installation. The public APK uses a separate package and signing key. Saves and settings stay in each installation. After a full build use `bash _tools/launcher.sh` for Java and resource changes only.

See [the workspace map and report workflow](CONTEXT.md). Layout follows [ICM Architect](https://github.com/RinDig/icm-architect). Launcher code derives from [Rexauto](https://github.com/Player124413/rexauto) under its [MIT license](01-launcher/LICENSE). The runtime is [ReXGlue](https://github.com/rexglue/rexglue-sdk) with [ReXGlue and Xenia notices](02-recomp/LICENSE.ReXGlue).

## Inspect launch settings

Open Display and choose Advanced runtime options. Paste multiple lines or use Add line, then Save options. In the running game press Back and choose Runtime options. The first section compares overrides with values captured after native initialization. Entries marked Not detected have no matching registered value in the capture. Changes apply at the next launch.
