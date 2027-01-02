#!/usr/bin/env python3
"""Compile the CAS and FSR 1 presentation shaders into the headers that patches/0037 carries.

Only needed when a shader changes. Run on Windows after applying the SDK patches; it uses fxc from
the Windows SDK and AMD's headers in third_party/fidelityfx.
"""

from __future__ import annotations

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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
