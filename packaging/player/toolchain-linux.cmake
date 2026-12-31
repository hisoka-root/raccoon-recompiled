# Compiles with the release's Clang against the libraries in ORC_SYSROOT: Ubuntu 22.04's C and
# Linux files, downloaded by setup, and GCC 13's C++ library from the release. Nothing comes from
# the PC's own /usr.
set(CMAKE_TRY_COMPILE_PLATFORM_VARIABLES ORC_TOOLS_DIR ORC_SYSROOT)

set(CMAKE_SYSTEM_PROCESSOR x86_64)
set(CMAKE_C_COMPILER "${ORC_TOOLS_DIR}/llvm/bin/clang")
set(CMAKE_CXX_COMPILER "${ORC_TOOLS_DIR}/llvm/bin/clang++")
set(CMAKE_AR "${ORC_TOOLS_DIR}/llvm/bin/llvm-ar")
set(CMAKE_RANLIB "${ORC_TOOLS_DIR}/llvm/bin/llvm-ranlib")
# The SDK otherwise prefers an ld.lld-20 installed on the PC
# (third_party/rexglue-sdk/cmake/rexglue_target.cmake).
set(REXGLUE_LLD "${ORC_TOOLS_DIR}/llvm/bin/ld.lld" CACHE FILEPATH "" FORCE)

set(CMAKE_SYSROOT "${ORC_SYSROOT}")
# --sysroot is repeated here because the SDK reads the C++ library from these flags alone
# (third_party/rexglue-sdk/cmake/rexglue_stdlib.cmake).
set(_orc_flags
    "--sysroot=\"${ORC_SYSROOT}\" --gcc-install-dir=\"${ORC_SYSROOT}/usr/lib/gcc/x86_64-linux-gnu/13\" -march=x86-64-v2")
set(CMAKE_C_FLAGS_INIT "${_orc_flags}")
set(CMAKE_CXX_FLAGS_INIT "${_orc_flags}")
set(CMAKE_EXE_LINKER_FLAGS_INIT "-fuse-ld=lld")
set(CMAKE_SHARED_LINKER_FLAGS_INIT "-fuse-ld=lld")
set(CMAKE_MODULE_LINKER_FLAGS_INIT "-fuse-ld=lld")

# The game finds its libraries beside itself.
set(CMAKE_BUILD_RPATH_USE_ORIGIN ON)
set(CMAKE_BUILD_RPATH "$ORIGIN")
