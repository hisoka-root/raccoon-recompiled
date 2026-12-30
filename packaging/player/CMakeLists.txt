# Builds the game on the player's PC against the SDK that ships in the release. The release holds
# this file as build-kit/source/CMakeLists.txt.
cmake_minimum_required(VERSION 3.25)
project(raccoon_recompiled LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(rexglue 0.15.0 EXACT REQUIRED CONFIG)

# The installed SDK has no excrypt library, so it is compiled here as the SDK compiles it
# (third_party/rexglue-sdk/thirdparty/CMakeLists.txt).
file(GLOB EXCRYPT_SOURCES excrypt/src/*.c excrypt/src/*.cpp)
add_library(excrypt STATIC ${EXCRYPT_SOURCES})
target_compile_options(excrypt PRIVATE -w -maes -msse4.1)
set_source_files_properties(
    excrypt/src/excrypt_bn_key.cpp excrypt/src/excrypt_bn_mod.cpp
    excrypt/src/excrypt_bn_pkcs1.cpp excrypt/src/excrypt_mem.cpp
    PROPERTIES COMPILE_OPTIONS "-include;cstring;-include;algorithm")
set_source_files_properties(
    excrypt/src/excrypt_sha2.c PROPERTIES COMPILE_OPTIONS "-Dmin(a,b)=((a)<(b)?(a):(b))")

include(orc_title.cmake)
orc_add_title(excrypt/src)
