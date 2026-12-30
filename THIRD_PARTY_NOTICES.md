# Third-party notices

The license texts of the components below are in the `licenses` folder of a release. In a source checkout, `tools/setup_sdk.py` places them in the SDK's install folder.

## FFmpeg (LGPL 2.1 or later)

This software uses libraries from the [FFmpeg](https://ffmpeg.org) project under the GNU Lesser General Public License, version 2.1 or later. Parts of `libavcodec` and `libavutil`, used to decode audio, are built into `rexkernel.dll`. No GPL or non-free parts of FFmpeg are enabled. This project does not own FFmpeg.

- License text: `licenses/FFmpeg/COPYING.LGPLv2.1`
- Exact source used: commit [`0604b464c7cb4ebc94940cf1f324a3b26b87717c`](https://github.com/wmarti/FFmpeg/tree/0604b464c7cb4ebc94940cf1f324a3b26b87717c) of `wmarti/FFmpeg`. Each release also offers it for download as `ffmpeg-source-0604b464.zip`, beside the program.
- Build scripts: [ReXGlue SDK v0.15.0](https://github.com/rexglue/rexglue-sdk/tree/v0.15.0), with the patches in this repository.

You may modify FFmpeg and replace `rexkernel.dll` with your own build of it: change the source in the SDK's `thirdparty/FFmpeg` folder, run `python tools/setup_sdk.py`, build the game, and copy the new `rexkernel.dll` over the one in the release. Nothing in this project's terms forbids modifying the software for your own use or reverse engineering it to debug such changes to the LGPL libraries.

## ReXGlue SDK and Xenia

The `rex*.dll` libraries are built from the [ReXGlue SDK](https://github.com/rexglue/rexglue-sdk) by Tom Clay, which derives in part from [Xenia](https://xenia.jp) by Ben Vanik and the Xenia project contributors. BSD 3-Clause license: `licenses/LICENSE`.

## Other libraries

The SDK includes further components, among them SDL3, Dear ImGui, spdlog, toml++, TLSF, xxHash, SIMDe, Tracy, glslang, Vulkan headers and libmspack. Each has its own folder under `licenses`.

## Microsoft Visual C++ runtime

`msvcp140*.dll` and `vcruntime140*.dll` are Microsoft's redistributable runtime files, distributed under the Visual Studio license terms.
