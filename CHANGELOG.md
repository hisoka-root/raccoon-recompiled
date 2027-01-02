# Changelog

## Unreleased

- VSync setting in RecompLauncher. Turning it off does not change the game's speed or frame rate.
- Smoother play, mainly at 60 fps: the game now waits for the graphics card much less often.
- Upscaling and Sharpening setting in RecompLauncher: AMD FSR 1 or CAS sharpening, for a crisper picture than the original smoothing. Works with both graphics backends, has a Sharpness setting, and is off by default. Updating rebuilds the game once.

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
