cmake_minimum_required(VERSION 3.25)
project(raccoon_recompiled LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

include(CTest)

option(ORC_BUILD_RECOMPILED_TITLE "Build the generated title runtime" OFF)
option(ORC_BUILD_XEX_INSPECTOR "Build the M0 SDK-backed XEX import inspector" OFF)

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
endif()

if(ORC_BUILD_RECOMPILED_TITLE)
    if(NOT EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/raccoon_recompiled_manifest.toml")
        message(FATAL_ERROR "Run python tools/codegen.py to create the local ReXGlue manifest")
    endif()

    rexglue_project(raccoon_recompiled OUTPUT_DIR generated/default)

    set(RACCOON_RECOMPILED_HOST_SOURCES src/runtime/recompiled_hooks.cpp)
    add_library(raccoon_recompiled_common OBJECT ${RACCOON_RECOMPILED_HOST_SOURCES})
    rexglue_setup_host_library(raccoon_recompiled_common)

    if(WIN32)
        add_executable(raccoon_recompiled WIN32 src/runtime/recompiled_main.cpp)
    else()
        add_executable(raccoon_recompiled src/runtime/recompiled_main.cpp)
    endif()

    rexglue_setup_target(raccoon_recompiled)
    target_link_libraries(raccoon_recompiled PRIVATE raccoon_recompiled_common excrypt)
    target_sources(raccoon_recompiled PRIVATE src/launcher/game_folder.cpp)
    target_include_directories(raccoon_recompiled PRIVATE
        src "${REXSDK_DIR}/thirdparty/excrypt/src")

    # The supported executable's hash has one home, known_builds.toml.
    file(STRINGS known_builds.toml ORC_KNOWN_HASH_LINE REGEX "^default_xex_sha256")
    string(REGEX MATCH "[0-9a-f]+\"" ORC_DEFAULT_XEX_SHA256 "${ORC_KNOWN_HASH_LINE}")
    string(REPLACE "\"" "" ORC_DEFAULT_XEX_SHA256 "${ORC_DEFAULT_XEX_SHA256}")
    string(LENGTH "${ORC_DEFAULT_XEX_SHA256}" ORC_HASH_LENGTH)
    if(NOT ORC_HASH_LENGTH EQUAL 64)
        message(FATAL_ERROR "known_builds.toml must hold exactly one default_xex_sha256")
    endif()
    target_compile_definitions(raccoon_recompiled PRIVATE
        ORC_DEFAULT_XEX_SHA256="${ORC_DEFAULT_XEX_SHA256}")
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
