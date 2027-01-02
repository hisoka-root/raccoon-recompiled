# Changelog

## Unreleased

Updating rebuilds the game once.

- Online play can use [recomp-lobby](https://github.com/hisoka-root/recomp-lobby), a small server that needs only Node.js, or runs free on Cloudflare.
- `server.txt` accepts `https://` addresses, a group code, and an `address=` line for VPN players.
- Internet play without a VPN: `upnp=on` or `address=public`. Not yet tried between two networks.

## 0.4.0

Updating rebuilds the game once.

- **Online play (experimental, Windows only).** Off by default. One player runs a small server, and everyone points the game at it. Tried only with two copies on one PC, which joined each other and loaded a mission; play between two PCs has not been tested. There is no voice chat. See [Online play](README.md#online-play-experimental-windows-only).

## 0.3.0

Updating rebuilds the game once.

- **Your own DLC now works.** Copy the package files from your Xbox 360 into the `dlc` folder next to your saves, and they are picked up when the game starts. Keep the files there; the game reads them in place. The Echo Six prologue, both expansion packs, and the weapon and costume packs were tried on Windows. Nemesis is a multiplayer mode and is not supported yet. In RecompLauncher, pick each package or use **Open DLC Folder**. See [Using your DLC](README.md#using-your-dlc).
- **Title Update 3 support (optional).** Choose your own copy in RecompLauncher, or put it in the `update` folder, and setup builds the updated game. Without it, some Echo Six Expansion Pack 2 missions are missing from free play. Tried on Windows. See [Using the title update](README.md#using-the-title-update).

## 0.2.0

Updating rebuilds the game once.

### Sharper picture
- New **Upscaling and Sharpening** setting in RecompLauncher. It changes how the picture is fitted to your screen. Off by default, and works with both Direct3D 12 and Vulkan.
  - **FSR 1** (AMD FidelityFX Super Resolution 1) enlarges the picture with cleaner edges than the original smoothing, then sharpens it. Large jumps are done in steps of at most 2x, such as 720p to 1440p to 4K.
  - **CAS sharpening** (AMD FidelityFX Contrast Adaptive Sharpening) is a milder option that crisps up the original picture.
- New **Sharpness** setting: Soft, Normal or Strong.
- These cannot add detail the game did not draw. For the sharpest picture, also raise **Internal Resolution**, which needs a stronger graphics card. Upscaling does nothing when Internal Resolution is larger than your screen.

### Smoother play
- Fewer pauses waiting for the graphics card, which reduces stutter, mainly at 60 fps. The game now copies back only small rendered images (up to 64 KB, previously 512 KB). Distant models still appeared in testing.

### Display
- New **VSync** setting in RecompLauncher, on by default. Turning it off stops the game waiting for your screen and may cause tearing. It does not change the game's speed or frame rate.

## 0.1.5

- Fixes music, weapons, dialogue and other sounds cutting out and popping back in. Updating rebuilds the game once.
- Audio Logging setting, off by default, for reporting sound problems.
- First Linux release, as an AppImage for 64-bit PCs with glibc 2.39 or newer (such as Ubuntu 24.04) and Vulkan. It has not been tested with the game.
- Experimental Vulkan graphics backend, off by default, in RecompLauncher's settings. The distant-model and glare fixes now work on it. It can stutter the first time through an area. Updating rebuilds the game once.

## 0.1.4

- Fixed music, speech and other sounds dropping out or playing at the wrong time during play. Updating rebuilds the game once.

## 0.1.3

- Fixed setup failing with "Setting up the compiler failed" on PCs without Visual Studio.
- Faster updates: setup now rebuilds the game only when something that goes into it has changed. Updating to 0.1.3 itself still rebuilds once.

## 0.1.2

- Fixed setup failing with "Compiling failed" for players west of UTC, including the Americas, during the hours just after a release was published.

## 0.1.1

- Experimental 60 fps, off by default. A short play test ran well; the full campaign has not been checked at 60 fps.
- RecompLauncher's settings screen now offers internal resolution, texture filtering, anti-aliasing, fullscreen, and keyboard and mouse. Every setting starts as the game shipped in 0.1.0.

## 0.1.0

First release. Windows x64 only. The download holds no game code: setup builds the game on your PC from your own copy.

**You need your own legal copy of the US Xbox 360 release**, as an extracted game folder. No game files are included. See the [supported game version](https://github.com/hisoka-root/raccoon-recompiled#supported-game-version).

### What works
- The campaign starts and plays with a controller, or with keyboard and mouse if enabled.
- Asks for your game folder on first run, checks the version and remembers it.
- Builds the game on your PC, without Visual Studio or administrator rights. Setup downloads Microsoft's C++ and Windows libraries after you accept their license, and needs about 4 GB of space.
- Works with [RecompLauncher](https://recomplauncher.com) through the included `recomplauncher.json`.

### Fixed during development
- Campaign crashes from the game's cooperative threads.
- Models disappearing at a distance, and moving blocks on screen.
- Overly strong glare around lights.

### Not yet verified
- A full playthrough, and saving and loading.
- Installing and updating through RecompLauncher itself.
- A PC without developer tools installed.

### Known limits
- Linux is not supported in this release.
- Runs at the game's original frame rate.
- Online play is not supported.
