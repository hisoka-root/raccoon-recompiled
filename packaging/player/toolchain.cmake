# Compiles with the release's Clang against the Microsoft libraries downloaded into ORC_MS_ROOT,
# whether or not Visual Studio is installed.
set(CMAKE_TRY_COMPILE_PLATFORM_VARIABLES ORC_TOOLS_DIR ORC_MS_ROOT)

# CMake's compiler checks build Debug by default, and setup downloads only the release libraries.
set(CMAKE_TRY_COMPILE_CONFIGURATION Release)

set(CMAKE_SYSTEM_PROCESSOR AMD64)
set(CMAKE_C_COMPILER "${ORC_TOOLS_DIR}/llvm/bin/clang.exe")
set(CMAKE_CXX_COMPILER "${ORC_TOOLS_DIR}/llvm/bin/clang++.exe")
set(CMAKE_RC_COMPILER "${ORC_TOOLS_DIR}/llvm/bin/llvm-rc.exe")
set(CMAKE_AR "${ORC_TOOLS_DIR}/llvm/bin/llvm-ar.exe")
set(CMAKE_RANLIB "${ORC_TOOLS_DIR}/llvm/bin/llvm-ranlib.exe")

set(CMAKE_C_FLAGS_INIT "-Xmicrosoft-windows-sys-root \"${ORC_MS_ROOT}\"")
set(CMAKE_CXX_FLAGS_INIT "-Xmicrosoft-windows-sys-root \"${ORC_MS_ROOT}\"")
set(_orc_sdk_include "${ORC_MS_ROOT}/Windows Kits/10/Include/10.0.26100")
set(CMAKE_RC_FLAGS_INIT "/I \"${_orc_sdk_include}/um\" /I \"${_orc_sdk_include}/shared\"")
