# Raccoon Recompiled

[![Latest release](https://img.shields.io/github/v/release/hisoka-root/raccoon-recompiled)](https://github.com/hisoka-root/raccoon-recompiled/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/hisoka-root/raccoon-recompiled/total)](https://github.com/hisoka-root/raccoon-recompiled/releases)
![Platforms: Windows and Linux (untested)](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20(untested)-blue)
[![License](https://img.shields.io/github/license/hisoka-root/raccoon-recompiled)](LICENSE)

<a href="https://recomplauncher.com"><img src="https://recomplauncher.com/assets/press/launcher/badge-dark.svg" alt="Get it on RecompLauncher" height="48"></a>

An unofficial, fan-made native PC static recompilation of the US Xbox 360 release of *Resident Evil: Operation Raccoon City*, built on the [ReXGlue SDK](https://github.com/rexglue/rexglue-sdk) v0.15.0. The aims are preservation and, later, improvements such as higher frame rates.

**60 fps (experimental):** off by default. Turn it on in RecompLauncher's settings, or start `raccoon_recompiled.exe --gpu.vblank_rate=120`. A short play test ran well; the full campaign has not been checked at 60 fps.

**Vulkan (experimental):** Direct3D 12 is the default. Choose Vulkan in RecompLauncher's settings, or add `--gpu.driver=vulkan`. Expect some stutter the first time through an area while shaders are built.

## You need your own legal copy of the game

**This repository contains no game, and it will not run without one.** You must own a legitimate copy of the US Xbox 360 release and supply its files yourself, as an already-extracted game folder.

- No game files, executables, art, audio, video, keys or title updates are included here, and none will be provided.
- Do not ask for game files or links to them in issues or discussions. Such posts will be removed.
- Do not attach game files, or code generated from them, to issues or pull requests.
- The project does not extract discs or disc images, and does not circumvent copy protection for you.
- Code generated from your copy stays on your computer. Do not share it, and do not attach it or your own builds to issues.

You are responsible for making sure that what you do with your copy is legal where you live.

## Supported game version

Only one copy of the game has been tested, and the build tools accept only that one:

| | |
|---|---|
| Release | US Xbox 360 retail (the same disc data also lists Australia / New Zealand and Rest of Europe) |
| Title ID | `4343081D` |
| Media ID (last 8 digits) | `335F4A76` |
| Executable version | `0.0.0.7`, or `0.0.3.7` with Title Update 3 applied |
| `default.xex` SHA-256 | `fe7fe92ebab218ec9c1734efadf201e6515d8a536595119dae19d195a56053bc` |
| Extracted folder | 3,229 files, 4,782,249,824 bytes |

The build scripts require the executable, the file count and the total size to match. A release checks the `default.xex` checksum and that the five `*_sh.xex` modules are present. Title Update 3 for this media ID is optional and is the only title update supported (see [Using the title update](#using-the-title-update)). Updates made for other discs will not work. Other regions, other releases and the PC version of the game are not supported.

To check your `default.xex` in PowerShell:

```powershell
Get-FileHash "D:\path\to\your\extracted\game\default.xex" -Algorithm SHA256
```

To check the whole folder, set `ORC_GAME_DIR` and run `python tools/validate_game_dir.py`.

## Legal

- This project is not affiliated with, authorised, sponsored or endorsed by Capcom, Microsoft or Slant Six Games.
- *Resident Evil*, *Operation Raccoon City* and related names are trademarks of Capcom Co., Ltd. Xbox and Xbox 360 are trademarks of Microsoft. All trademarks belong to their owners and are used here only to say which game this works with.
- All rights to the game and its content remain with their owners. The license below grants no rights to them.
- The software comes with no warranty. Use it at your own risk.
- Rights holders with a concern can open an issue on this repository.

## Status

| Platform | State |
|---|---|
| Windows x64 | The campaign starts and is playable with a controller. Saving and loading work. A full playthrough has not been verified. |
| Linux x64 | Released as an AppImage from 0.1.5. It has **not been tested** with the game. It uses the Vulkan backend. |

Check the [Releases](https://github.com/hisoka-root/raccoon-recompiled/releases) page for downloads. If none is listed, build it yourself from your own game files.

## Installing a release

A release holds **no game files and no code translated from them**. It holds a setup program, the SDK and a compiler, and it builds the game on your PC from your own copy. Expect a few minutes and about 4 GB of free space.

- **With [RecompLauncher](https://recomplauncher.com):** pick your game folder, accept Microsoft's license terms for the download, and let it set up. Its settings screen offers the graphics backend, internal resolution, texture filtering, anti-aliasing, fullscreen, and keyboard and mouse.
- **By hand:** unzip into a folder you can write to (not Program Files) and start `raccoon_recompiled.exe`. It asks for your game folder, then asks you to accept the license terms.

Setup downloads about 600 MB of Microsoft's C++ and Windows libraries, under [Microsoft's license terms](https://visualstudio.microsoft.com/license-terms/). Nothing else is downloaded, and Visual Studio is not needed. The game is built into `built\`, saves and settings go to `user\` (or where RecompLauncher says), and a failed setup leaves its details in `setup.log`. That log can quote code translated from the game, so do not post it publicly. Do not share the `built` folder.

## Using the title update

The game works without it. Some DLC content, such as Echo Six Expansion Pack 2's missions in free play, needs Title Update 3 from your own Xbox 360, made for the disc with media ID `335F4A76`. On the console's drive it is usually under `Content\0000000000000000\4343081D\000B0000\`, or in `Cache`.

- **RecompLauncher:** choose the file under **Title Update 3**, or press **Open Update Folder** and copy it there.
- **Without a launcher:** copy it into the `user/update` folder beside the program (Linux AppImage: `~/.local/share/raccoon-recompiled/user/update`).

Setup builds the game again, which takes a few minutes, whenever you add or remove the update. Title Update 3 includes the earlier updates; older ones are not supported. Your game folder is not changed.

## Using your DLC

If you own downloadable content for the US Xbox 360 release, the game can use it. You need the package files from your own console. On an Xbox 360 drive they are normally in `Content\0000000000000000\4343081D\00000002\`, and have long names with no file extension.

**With RecompLauncher**, either pick each package file in the game's Add-ons rows, or press **Open DLC Folder** and copy them all there.

**Without a launcher:**

1. Start the game once. It creates a `dlc` folder next to your saves.
2. Copy the package files into that folder. Do not unpack or rename them.
3. Start the game again. Packages are picked up at startup.

Where the `dlc` folder is:

| How you installed | Folder |
|---|---|
| Windows, by hand | `user\dlc` beside `raccoon_recompiled.exe` |
| Linux AppImage | `~/.local/share/raccoon-recompiled/user/dlc` (or under `XDG_DATA_HOME`) |
| RecompLauncher | The **Open DLC Folder** button |

The game reads each package from where it is, so keep the files there. Removing a file, or clearing its row, removes that DLC.

The Echo Six prologue, both Echo Six expansion packs, and the weapon and costume packs have been tried on Windows. Nemesis is a multiplayer mode and has not been tried. No DLC is included with this project.

## Online play (experimental, Windows only)

Online co-op works through a small server that players run themselves. This project hosts none. So far it has only been tried with **two copies on one PC**: they found each other, joined and loaded a mission. **Play between two PCs has not been tested**, and neither has a full mission, the versus modes or Nemesis. There is **no voice chat**, so use a separate app to talk.

Every player needs the same version of this project and the same downloadable content installed.

### One player runs the server

One player provides the server. There are two to choose from:

- **[recomp-lobby](https://github.com/hisoka-root/recomp-lobby)**, a small server made for this. It runs with `node local.js` (only Node.js needed), or on a free Cloudflare account so that no PC has to keep it running; see its README. The address ends in a group code that you make up, such as `192.168.1.20:36000/your-group-code`. Anyone who knows the code can see the host's IP address and remove your lobbies. Both ways have worked with two copies on one PC.
- **[Xenia-WebServices](https://github.com/AdrianCassar/Xenia-WebServices)**, a separate MIT-licensed project. It needs Node.js and MongoDB, and listens on TCP port 36000. It has no passwords: use your home network or a private VPN between friends, and do not open it to the whole internet.

### Every player, including the one running the server

1. Turn online play on.
   - **RecompLauncher:** set **Online Play** to **On**.
   - **By hand:** start the game with `--netplay.server=file`.
2. Start the game once and close it. This creates `netplay\server.txt`.
3. Open that file (**Open Multiplayer Folder** in RecompLauncher, otherwise `user\netplay` beside the program) and add the server's address on its own line, for example `192.168.1.20:36000/your-group-code` or `https://recomp-lobby.yourname.workers.dev/your-group-code`. The player running the server uses their own network or VPN address here too, not `127.0.0.1`, or others cannot reach their game.
4. Start the server, then the game, and use the game's own online menus.

### Playing over the internet

Players connect to each other directly, so each one has to be reachable. **This has not been tried between two networks yet.** Every player picks one of these and adds it as a second line in `server.txt`:

| Your setup | Line to add |
| --- | --- |
| Same home network | none |
| A VPN between friends | `address=` and this PC's VPN address, such as `address=100.64.0.2` |
| Router with UPnP | `upnp=on`: the game asks the router to open UDP 1000 and 1001 while it runs |
| Ports forwarded by hand (UDP 1000 and 1001 to this PC) | `address=public`, or `address=` and your public IP address |

With `upnp=on` or a public address, your public IP address is listed in the lobby for anyone who can use your server. Only one PC per home network can use these two. A player on the same network as one who does may not be able to join.

Players connect to each other directly. Windows may ask you to let the game through the firewall, and the game uses UDP ports 1000 and 1001. A home network or a private VPN avoids setting up your router. If the game picks the wrong network adapter, add `--netplay.address=<your address>`.

If the server cannot be reached, the game carries on offline.

## Installing on Linux (untested)

The Linux release is one file, `RaccoonRecompiled-v<version>-Linux-x64.AppImage`. It needs a 64-bit PC with glibc 2.39 or newer (Ubuntu 24.04, Fedora 40 or newer; `ldd --version` shows yours), a Vulkan-capable graphics driver and about 6 GB of free space. **Nobody has run the game on Linux yet**, so expect problems and please report them.

- **With RecompLauncher:** pick your game folder and let it set up.
- **By hand:** make the file executable and start it from a terminal, so you can see setup's progress:

```
chmod +x RaccoonRecompiled-v*-Linux-x64.AppImage
./RaccoonRecompiled-v*-Linux-x64.AppImage --game_data_root=/path/to/your/extracted/game
```

Later starts remember the folder. Setup downloads about 10 MB of Ubuntu's C, X11 and Wayland development files from `archive.ubuntu.com`; the compiler and the C++ library are in the AppImage, so nothing has to be installed. Run directly, the AppImage keeps the built game, saves and `setup.log` in `~/.local/share/raccoon-recompiled` (or under `XDG_DATA_HOME`).

## Building from source on Windows

You need:

- your extracted US game folder
- Git and Python 3.11 or newer
- Visual Studio with the C++ workload, plus LLVM/Clang, CMake 3.25 or newer, Ninja and the Vulkan SDK
- about 15 GB of free disk space

Run these from a Visual Studio x64 developer PowerShell:

```powershell
git clone --recursive https://github.com/hisoka-root/raccoon-recompiled.git
cd raccoon-recompiled
python tools/setup_sdk.py
$env:ORC_GAME_DIR = "D:\path\to\your\extracted\game"
python tools/codegen.py
cmake --preset win-amd64
cmake --build --preset win-amd64-relwithdebinfo
```

## Running

Start `out\build\win-amd64\RelWithDebInfo\raccoon_recompiled.exe`. The first time, it asks for your extracted game folder and remembers it in `user\game_folder.txt` beside the program. Delete that file to choose again. A launcher or script can name the folder instead with `--game_data_root=<folder>` or the `ORC_GAME_DIR` environment variable.

`setup_sdk.py` applies the patches in [`patches/`](patches) to the pinned SDK and builds it. `codegen.py` checks your game folder against [`known_builds.toml`](known_builds.toml) and generates code from it into ignored folders.

## Making a release

The [Release workflow](.github/workflows/release.yml) builds it on GitHub and creates a draft: run it from the Actions tab with a version such as `0.1.0`, then check the draft and publish it. It needs no game files.

## Controls

A controller is recommended. For keyboard and mouse, set `$env:REX_HID_MNK_MODE = "true"` before launching: WASD moves, Space confirms and Enter is Start.

Press F4 in game to open the settings overlay.

## Reporting problems

Say what you did, what happened, and your GPU and driver. Error codes, addresses and hashes are fine to include. Screenshots of a graphics fault are fine. Do not include game files, generated code, shader or memory dumps.

## License

The original code in this repository is released under the [MIT License](LICENSE).

Third-party components, including FFmpeg under the LGPL, are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

The files in [`patches/`](patches) modify the ReXGlue SDK, which derives in part from the [Xenia](https://xenia.jp) project. They remain under the SDK's license, reproduced in [`patches/LICENSE`](patches/LICENSE). The SDK and its dependencies keep their own licenses.

## Credits

- [ReXGlue SDK](https://github.com/rexglue/rexglue-sdk) by Tom Clay
- [Xenia](https://xenia.jp), by Ben Vanik and the Xenia project contributors
