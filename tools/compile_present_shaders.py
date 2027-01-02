#!/usr/bin/env python3
"""Compile the CAS and FSR 1 presentation shaders into the headers that patches/0037 carries.

Only needed when a shader changes. Run on Windows after applying the SDK patches; it uses fxc from
the Windows SDK for Direct3D 12 (.hlsl), glslangValidator for Vulkan (.frag) and AMD's headers in
third_party/fidelityfx. Pass the path of glslangValidator (from the Vulkan SDK, or built from the
SDK's thirdparty/glslang) unless it is on PATH.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHADERS = ROOT / "third_party" / "rexglue-sdk" / "src" / "gpu" / "xenos" / "host" / "shaders"
PROGRAMS = (
    ("guest_output_cas_ps", "kGuestOutputCasPS"),
    ("guest_output_fsr_easu_ps", "kGuestOutputFsrEasuPS"),
    ("guest_output_fsr_rcas_ps", "kGuestOutputFsrRcasPS"),
)


def main() -> int:
    glslang = sys.argv[1] if len(sys.argv) > 1 else shutil.which("glslangValidator")
    if not glslang:
        print("Give the path of glslangValidator.", file=sys.stderr)
        return 2
    kits = Path(r"C:\Program Files (x86)\Windows Kits\10\bin")
    compilers = sorted(kits.glob("*/x64/fxc.exe"))
    if not compilers:
        print("fxc.exe from the Windows SDK was not found.", file=sys.stderr)
        return 2
    for name, symbol in PROGRAMS:
        header = SHADERS / "bytecode" / "d3d12_5_1" / f"{name}.h"
        subprocess.run(
            [str(compilers[-1]), "/nologo", "/T", "ps_5_1", "/E", "main", "/O3",
             "/I", str(ROOT / "third_party" / "fidelityfx"), "/Vn", symbol, "/Fh", str(header),
             str(SHADERS / f"{name}.hlsl")],
            check=True,
        )
        subprocess.run(
            [glslang, "-V", f"-I{ROOT / 'third_party' / 'fidelityfx'}", "--vn", symbol,
             "-o", str(SHADERS / "vulkan_spirv" / f"{name}.h"), str(SHADERS / f"{name}.frag")],
            check=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
