# Third-party notices

The license texts of the components below are in the `licenses` folder of a release. In a source checkout, `tools/setup_sdk.py` places them in the SDK's install folder.

## FFmpeg (LGPL 2.1 or later)

This software uses libraries from the [FFmpeg](https://ffmpeg.org) project under the GNU Lesser General Public License, version 2.1 or later. Parts of `libavcodec` and `libavutil`, used to decode audio, are built into `rexkernel.dll`. No GPL or non-free parts of FFmpeg are enabled. This project does not own FFmpeg.

- License text: `licenses/FFmpeg/COPYING.LGPLv2.1`
- Exact source used: commit [`0604b464c7cb4ebc94940cf1f324a3b26b87717c`](https://github.com/wmarti/FFmpeg/tree/0604b464c7cb4ebc94940cf1f324a3b26b87717c) of `wmarti/FFmpeg`. Each release also offers it for download as `ffmpeg-source-0604b464.zip`, beside the program.
- Build scripts: [ReXGlue SDK v0.15.0](https://github.com/rexglue/rexglue-sdk/tree/v0.15.0), with the patches in this repository.

You may modify FFmpeg and replace `rexkernel.dll` with your own build of it: change the source in the SDK's `thirdparty/FFmpeg` folder, run `python tools/setup_sdk.py`, build the game, and copy the new `rexkernel.dll` over the one in the release's `build-kit\sdk\bin` folder and its `built` folder. Nothing in this project's terms forbids modifying the software for your own use or reverse engineering it to debug such changes to the LGPL libraries.

## ReXGlue SDK and Xenia

The `rex*.dll` libraries are built from the [ReXGlue SDK](https://github.com/rexglue/rexglue-sdk) by Tom Clay, which derives in part from [Xenia](https://xenia.jp) by Ben Vanik and the Xenia project contributors. BSD 3-Clause license: `licenses/LICENSE`.

## AMD FidelityFX Super Resolution 1 and Contrast Adaptive Sharpening

The upscaling and sharpening shaders in the graphics libraries are built from AMD's [FSR 1](https://github.com/GPUOpen-Effects/FidelityFX-FSR) and [CAS](https://github.com/GPUOpen-Effects/FidelityFX-CAS) headers (`third_party/fidelityfx`), MIT license:

Copyright (c) 2017-2019 and 2021 Advanced Micro Devices, Inc. All rights reserved.

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Linux release

On Linux the same libraries are `librex*.so`; FFmpeg is in `librexkernel.so` and can be replaced the same way, in the AppImage's `build-kit/sdk/lib` folder (unpack it with `--appimage-extract`) and in the `built` folder.

The AppImage also carries GCC's C++ library and GCC 13's headers (GPL 3.0 with the GCC Runtime Library Exception), the system libraries its build tools need, from Ubuntu 24.04 (their license files are in `licenses/tools`), and the [AppImage runtime](https://github.com/AppImage/type2-runtime) (MIT, with statically linked libraries listed by that project). Setup downloads Ubuntu's C, X11 and Wayland development packages from Ubuntu; they are not part of this project or its releases.

## Other libraries

The SDK includes further components, among them SDL3, Dear ImGui, spdlog, toml++, TLSF, xxHash, SIMDe, Tracy, glslang, Vulkan headers and libmspack. Each has its own folder under `licenses`.

## Build tools in a release

A release carries tools that build the game on your PC, unmodified, from their projects' own releases: [LLVM/Clang](https://llvm.org) (Apache 2.0 with LLVM exceptions), [CMake](https://cmake.org) (BSD 3-Clause), [Ninja](https://ninja-build.org) (Apache 2.0) and [xwin](https://github.com/Jake-Shadle/xwin) (MIT or Apache 2.0). License texts: `licenses/tools`. The encryption routines it compiles are [ExCrypt](https://github.com/emoose/ExCrypt), under the license in `licenses/excrypt`.

## Microsoft libraries downloaded at setup

Setup downloads the Microsoft C++ and Windows SDK headers and libraries from Microsoft, only after you accept the [Microsoft Software License Terms](https://visualstudio.microsoft.com/license-terms/). They are not part of this project or its releases.

## Microsoft Visual C++ runtime

`msvcp140*.dll` and `vcruntime140*.dll` are Microsoft's redistributable runtime files, distributed under the Visual Studio license terms.
