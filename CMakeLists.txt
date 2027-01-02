cmake_minimum_required(VERSION 3.25)
project(raccoon_recompiled LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

include(CTest)
include(cmake/orc_title.cmake)

option(ORC_BUILD_RECOMPILED_TITLE "Build the generated title runtime" OFF)
option(ORC_BUILD_XEX_INSPECTOR "Build the M0 SDK-backed XEX import inspector" OFF)
option(ORC_BUILD_LAUNCHER "Build the release's setup and start program" OFF)

if(ORC_BUILD_RECOMPILED_TITLE OR ORC_BUILD_XEX_INSPECTOR)
    set(REXSDK_DIR "${CMAKE_CURRENT_SOURCE_DIR}/third_party/rexglue-sdk" CACHE PATH "ReXGlue SDK source tree")
    if(NOT EXISTS "${REXSDK_DIR}/CMakeLists.txt")
        message(FATAL_ERROR "ReXGlue source tree not found at REXSDK_DIR")
    endif()

    find_program(SCCACHE_PROGRAM NAMES sccache)
    if(SCCACHE_PROGRAM)
        set(CMAKE_C_COMPILER_LAUNCHER "${SCCACHE_PROGRAM}")
        set(CMAKE_CXX_COMPILER_LAUNCHER "${SCCACHE_PROGRAM}")
    endif()

    if(ORC_BUILD_RECOMPILED_TITLE)
        file(STRINGS "${REXSDK_DIR}/src/codegen/phase_register.cpp" ORC_PDATA_PATCH_MARKER
            REGEX "state.millicode_runs.insert")
        file(STRINGS "${REXSDK_DIR}/src/codegen/function_graph.cpp" ORC_VMX128_PATCH_MARKER
            REGEX "SynthesizeVMX128MillicodeInstruction")
        file(STRINGS "${REXSDK_DIR}/src/kernel/memory.cpp" ORC_CRASH_CONTEXT_PATCH_MARKER
            REGEX "guest PPC thread=")
        file(STRINGS "${REXSDK_DIR}/src/kernel/xboxkrnl/xboxkrnl_xex.cpp" ORC_XEX_LOAD_CONTEXT_PATCH_MARKER
            REGEX "XexLoadImage failed status=")
        file(STRINGS "${REXSDK_DIR}/src/kernel/xboxkrnl/xboxkrnl_io.cpp" ORC_FILE_OPEN_CONTEXT_PATCH_MARKER
            REGEX "NtCreateFile failed path=.*caller_lr=")
        file(STRINGS "${REXSDK_DIR}/src/gpu/xenos/xenos_settings.h" ORC_READBACK_LIMIT_PATCH_MARKER
            REGEX "readback_resolve_max_kb")
        file(STRINGS "${REXSDK_DIR}/src/gpu/xenos/d3d12/command_processor.cpp" ORC_OCCLUSION_PATCH_MARKER
            REGEX "CloseOcclusionQuerySegment")
        if(NOT ORC_PDATA_PATCH_MARKER OR NOT ORC_VMX128_PATCH_MARKER OR
           NOT ORC_CRASH_CONTEXT_PATCH_MARKER OR NOT ORC_XEX_LOAD_CONTEXT_PATCH_MARKER OR
           NOT ORC_FILE_OPEN_CONTEXT_PATCH_MARKER OR NOT ORC_READBACK_LIMIT_PATCH_MARKER OR
           NOT ORC_OCCLUSION_PATCH_MARKER)
            message(FATAL_ERROR "Run python tools/setup_sdk.py before configuring the title target")
        endif()
    endif()

    add_subdirectory("${REXSDK_DIR}" "${CMAKE_BINARY_DIR}/rexglue-sdk")
endif()

add_executable(orc_runtime src/runtime/main.cpp)
if(BUILD_TESTING)
    add_test(NAME runtime_smoke COMMAND orc_runtime)

    add_executable(orc_game_folder_test
        tests/native/game_folder_test.cpp src/launcher/game_folder.cpp)
    target_include_directories(orc_game_folder_test PRIVATE src)
    add_test(NAME game_folder COMMAND orc_game_folder_test)

    add_executable(orc_setup_plan_test
        tests/native/setup_plan_test.cpp src/launcher/setup_plan.cpp)
    target_include_directories(orc_setup_plan_test PRIVATE src)
    add_test(NAME setup_plan COMMAND orc_setup_plan_test)
endif()

if(ORC_BUILD_RECOMPILED_TITLE)
    if(NOT EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/raccoon_recompiled_manifest.toml")
        message(FATAL_ERROR "Run python tools/codegen.py to create the local ReXGlue manifest")
    endif()
    orc_add_title("${REXSDK_DIR}/thirdparty/excrypt/src")
endif()

# The program that ships in a release and builds the game on the player's PC. Windows only, and
# needs neither the SDK nor any game file.
if(ORC_BUILD_LAUNCHER AND NOT WIN32)
    # The Linux release's AppRun. It links its own C++ library, so it starts on any PC with a
    # new enough glibc.
    orc_read_default_xex_hash(ORC_LAUNCHER_XEX_SHA256)
    enable_language(C)  # for excrypt's SHA-256
    set(ORC_EXCRYPT "${CMAKE_CURRENT_SOURCE_DIR}/third_party/rexglue-sdk/thirdparty/excrypt/src")
    add_executable(orc_launcher src/launcher/setup_main_linux.cpp src/launcher/setup_plan.cpp
        src/launcher/game_folder.cpp "${ORC_EXCRYPT}/excrypt_sha2.c")
    set_source_files_properties("${ORC_EXCRYPT}/excrypt_sha2.c"
        PROPERTIES COMPILE_OPTIONS "-w;-maes;-msse4.1;-Dmin(a,b)=((a)<(b)?(a):(b))")
    target_include_directories(orc_launcher PRIVATE src "${ORC_EXCRYPT}")
    orc_read_known_hash(title_update_xexp_sha256 ORC_LAUNCHER_UPDATE_SHA256)
    target_compile_definitions(orc_launcher PRIVATE
        ORC_DEFAULT_XEX_SHA256="${ORC_LAUNCHER_XEX_SHA256}"
        ORC_UPDATE_XEXP_SHA256="${ORC_LAUNCHER_UPDATE_SHA256}")
    target_link_libraries(orc_launcher PRIVATE ${CMAKE_DL_LIBS})
    target_link_options(orc_launcher PRIVATE -static-libstdc++ -static-libgcc)
elseif(ORC_BUILD_LAUNCHER)
    orc_read_default_xex_hash(ORC_LAUNCHER_XEX_SHA256)
    add_executable(orc_launcher WIN32
        src/launcher/setup_main.cpp src/launcher/setup_plan.cpp src/launcher/game_folder.cpp)
    target_include_directories(orc_launcher PRIVATE src)
    orc_read_known_hash(title_update_xexp_sha256 ORC_LAUNCHER_UPDATE_SHA256)
    target_compile_definitions(orc_launcher PRIVATE
        ORC_DEFAULT_XEX_SHA256="${ORC_LAUNCHER_XEX_SHA256}"
        ORC_UPDATE_XEXP_SHA256="${ORC_LAUNCHER_UPDATE_SHA256}" UNICODE _UNICODE NOMINMAX)
    target_link_libraries(orc_launcher PRIVATE bcrypt ole32 shell32 user32)
    set_property(TARGET orc_launcher PROPERTY MSVC_RUNTIME_LIBRARY MultiThreaded)
endif()

if(ORC_BUILD_XEX_INSPECTOR)
    add_executable(orc_inspect_xex tools/inspect_xex.cpp)
    target_include_directories(orc_inspect_xex PRIVATE
        "${REXSDK_DIR}/include"
        "${REXSDK_DIR}/src"
    )
    target_link_libraries(orc_inspect_xex PRIVATE
        rexfilesystem-objects
        rexbase
        excrypt
        mspack
    )
    add_custom_command(TARGET orc_inspect_xex POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            "$<TARGET_FILE:rexbase>"
            "$<TARGET_FILE_DIR:orc_inspect_xex>"
        VERBATIM
    )
endif()
