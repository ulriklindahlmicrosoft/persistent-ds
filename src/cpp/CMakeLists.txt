# C++ implementation of pds: the runtime library that the generated code uses.

set(PdsGeneratedDirectory "${CMAKE_CURRENT_BINARY_DIR}/generated")

# The header of every entity file, compiled by flatc with the same options that pdsc uses
add_custom_command(
    OUTPUT "${PdsGeneratedDirectory}/pds/header_generated.h"
    COMMAND flatbuffers::flatc --cpp --cpp-std c++17 --scoped-enums --gen-compare
            -o "${PdsGeneratedDirectory}/pds" "${CMAKE_CURRENT_SOURCE_DIR}/pds/header.fbs"
    DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/pds/header.fbs" flatbuffers::flatc
    COMMENT "Generating FlatBuffers code for header.fbs"
)

add_library(pds STATIC
    pds/Entity.h
    pds/EntityFile.cpp
    pds/EntityFile.h
    pds/FolderStore.cpp
    pds/FolderStore.h
    pds/Hash.cpp
    pds/Hash.h
    pds/Hasher.cpp
    pds/Hasher.h
    pds/MappedFile.cpp
    pds/MappedFile.h
    pds/ValidationReport.cpp
    pds/ValidationReport.h
    pds/fwd.h
    pds/header.fbs
    pds/reading.h
    pds/validation.cpp
    pds/validation.h
    "${PdsGeneratedDirectory}/pds/header_generated.h"
)
add_library(pds::pds ALIAS pds)

target_include_directories(pds PUBLIC
    "${CMAKE_CURRENT_SOURCE_DIR}"
    "${PdsGeneratedDirectory}"
)
target_link_libraries(pds PUBLIC flatbuffers::flatbuffers)

if(PDS_WITH_XXHASH)
    target_link_libraries(pds PRIVATE xxHash::xxhash)
    target_compile_definitions(pds PRIVATE PDS_WITH_XXHASH)
endif()
if(PDS_WITH_BLAKE3)
    target_link_libraries(pds PRIVATE BLAKE3::blake3)
    target_compile_definitions(pds PRIVATE PDS_WITH_BLAKE3)
endif()

pds_set_warnings(pds)
