# Proves that a release's own tools can build against its SDK. Needs no game files; used by
# tools/check_release.py. ORC_KIT is the unzipped release's build-kit folder.
cmake_minimum_required(VERSION 3.25)
project(orc_release_check LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(rexglue 0.15.0 EXACT REQUIRED CONFIG)

file(GLOB EXCRYPT_SOURCES "${ORC_KIT}/source/excrypt/src/*.c")
list(FILTER EXCRYPT_SOURCES INCLUDE REGEX "excrypt_sha2\\.c$")
add_executable(orc_release_check check.cpp ${EXCRYPT_SOURCES}
    "${ORC_KIT}/source/src/launcher/game_folder.cpp")
set_source_files_properties(${EXCRYPT_SOURCES}
    PROPERTIES COMPILE_OPTIONS "-Dmin(a,b)=((a)<(b)?(a):(b))")
target_include_directories(orc_release_check PRIVATE
    "${ORC_KIT}/source/src" "${ORC_KIT}/source/excrypt/src")
target_link_libraries(orc_release_check PRIVATE rex::app rex::kernel rex::base)
rexglue_configure_target(orc_release_check NO_COPY)
