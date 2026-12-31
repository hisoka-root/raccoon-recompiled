# Lays out the folder the game is compiled against: the Ubuntu packages listed in the release's
# sysroot.txt ("<sha256> <address>" lines), with the release's GCC files on top. Does nothing when
# ORC_SYSROOT already matches. Run as:
#   cmake -DORC_KIT=<build-kit> -DORC_SYSROOT=<folder> -P fetch_sysroot.cmake
cmake_minimum_required(VERSION 3.25)

file(SHA256 "${ORC_KIT}/sysroot.txt" wanted)
file(SHA256 "${ORC_KIT}/version.txt" release)
set(marker "${ORC_SYSROOT}/complete.txt")
if(EXISTS "${marker}")
    file(READ "${marker}" have)
    if(have STREQUAL "${wanted} ${release}")
        return()
    endif()
endif()

file(REMOVE_RECURSE "${ORC_SYSROOT}")
set(downloads "${ORC_SYSROOT}.downloads")
file(MAKE_DIRECTORY "${ORC_SYSROOT}" "${downloads}")
file(STRINGS "${ORC_KIT}/sysroot.txt" packages)
foreach(package IN LISTS packages)
    separate_arguments(fields UNIX_COMMAND "${package}")
    list(GET fields 0 hash)
    list(GET fields 1 address)
    get_filename_component(name "${address}" NAME)
    message(STATUS "Downloading ${name}")
    file(DOWNLOAD "${address}" "${downloads}/${name}"
        EXPECTED_HASH "SHA256=${hash}" TLS_VERIFY ON INACTIVITY_TIMEOUT 120 STATUS status)
    list(GET status 0 code)
    if(NOT code EQUAL 0)
        message(FATAL_ERROR "Downloading ${name} failed: ${status}")
    endif()
    # A .deb is an ar archive holding the files in data.tar.*.
    file(REMOVE_RECURSE "${downloads}/unpacked")
    file(ARCHIVE_EXTRACT INPUT "${downloads}/${name}" DESTINATION "${downloads}/unpacked")
    file(GLOB data "${downloads}/unpacked/data.tar*")
    file(ARCHIVE_EXTRACT INPUT "${data}" DESTINATION "${ORC_SYSROOT}")
endforeach()
file(REMOVE_RECURSE "${downloads}")

# Programs and linker scripts name /lib and /lib64. Ubuntu keeps some or all of those files under
# /usr, so both names must lead to the same folder.
foreach(folder lib lib64)
    file(MAKE_DIRECTORY "${ORC_SYSROOT}/usr/${folder}")
    if(EXISTS "${ORC_SYSROOT}/${folder}")
        file(COPY "${ORC_SYSROOT}/${folder}/" DESTINATION "${ORC_SYSROOT}/usr/${folder}")
        file(REMOVE_RECURSE "${ORC_SYSROOT}/${folder}")
    endif()
    file(CREATE_LINK "usr/${folder}" "${ORC_SYSROOT}/${folder}" SYMBOLIC)
endforeach()

# A link to "/lib/..." would leave the sysroot and point at the PC's own files.
file(GLOB_RECURSE entries LIST_DIRECTORIES true "${ORC_SYSROOT}/*")
foreach(entry IN LISTS entries)
    if(IS_SYMLINK "${entry}")
        file(READ_SYMLINK "${entry}" target)
        if(IS_ABSOLUTE "${target}")
            get_filename_component(folder "${entry}" DIRECTORY)
            file(RELATIVE_PATH target "${folder}" "${ORC_SYSROOT}${target}")
            file(CREATE_LINK "${target}" "${entry}" SYMBOLIC)
        endif()
    endif()
endforeach()

file(COPY "${ORC_KIT}/gcc/usr" DESTINATION "${ORC_SYSROOT}")
file(WRITE "${marker}" "${wanted} ${release}")
