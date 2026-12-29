cmake_minimum_required(VERSION 3.30)
project(pds VERSION 0.1.0 DESCRIPTION "Persistent Data Storage" LANGUAGES CXX)

option(PDS_BUILD_TESTS "Download GoogleTest and build the tests" ${PROJECT_IS_TOP_LEVEL})
option(PDS_BUILD_EXAMPLES "Generate and build the examples in examples/" ${PROJECT_IS_TOP_LEVEL})

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Show targets in folders in IDEs such as Visual Studio
set_property(GLOBAL PROPERTY USE_FOLDERS ON)

# Download GoogleTest, FlatBuffers and the hash libraries. The options PDS_WITH_XXHASH and
# PDS_WITH_BLAKE3 choose the hash libraries.
include(cmake/Dependencies.cmake)

# Create the Python virtual environment, for the generator pdsc and its tests
include(cmake/Python.cmake)

# pds_add_library(), which runs pdsc and adds the library it generates
include(cmake/Pds.cmake)

# Turns on the compiler warnings used for the code of pds
function(pds_set_warnings Target)
    if(MSVC)
        target_compile_options(${Target} PRIVATE /W4 /permissive-)
    else()
        target_compile_options(${Target} PRIVATE -Wall -Wextra -Wpedantic)
    endif()
endfunction()

add_subdirectory(src/pdsc)

if(PDS_BUILD_EXAMPLES)
    add_subdirectory(examples)
endif()
