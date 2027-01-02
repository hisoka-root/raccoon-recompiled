# The title executable, shared by the developer build (CMakeLists.txt) and the build on a
# player's PC (packaging/player/CMakeLists.txt). Call after the SDK is available, from the folder
# that holds src/, generated/ and known_builds.toml.

# The supported executable's hash has one home, known_builds.toml.
function(orc_read_known_hash key out_var)
    file(STRINGS known_builds.toml line REGEX "^${key}")
    string(REGEX MATCH "[0-9a-f]+\"" hash "${line}")
    string(REPLACE "\"" "" hash "${hash}")
    string(LENGTH "${hash}" length)
    if(NOT length EQUAL 64)
        message(FATAL_ERROR "known_builds.toml must hold exactly one ${key}")
    endif()
    set(${out_var} "${hash}" PARENT_SCOPE)
endfunction()

function(orc_read_default_xex_hash out_var)
    orc_read_known_hash(default_xex_sha256 hash)
    set(${out_var} "${hash}" PARENT_SCOPE)
endfunction()

# excrypt_include is the folder with excrypt_sha2.h; an excrypt target must exist.
macro(orc_add_title excrypt_include)
    rexglue_project(raccoon_recompiled OUTPUT_DIR generated/default)

    add_library(raccoon_recompiled_common OBJECT src/runtime/recompiled_hooks.cpp)
    rexglue_setup_host_library(raccoon_recompiled_common)

    if(WIN32)
        add_executable(raccoon_recompiled WIN32 src/runtime/recompiled_main.cpp)
    else()
        add_executable(raccoon_recompiled src/runtime/recompiled_main.cpp)
    endif()

    rexglue_setup_target(raccoon_recompiled)
    target_link_libraries(raccoon_recompiled PRIVATE raccoon_recompiled_common excrypt)
    target_sources(raccoon_recompiled PRIVATE src/launcher/game_folder.cpp)
    target_include_directories(raccoon_recompiled PRIVATE src "${excrypt_include}")

    orc_read_default_xex_hash(ORC_DEFAULT_XEX_SHA256)
    target_compile_definitions(raccoon_recompiled PRIVATE
        ORC_DEFAULT_XEX_SHA256="${ORC_DEFAULT_XEX_SHA256}")
endmacro()
