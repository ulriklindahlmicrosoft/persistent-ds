# Downloads the external libraries that pds uses.
#
# Each dependency is pinned to a release and checked with a SHA256 hash.
# To update one, change its URL and the hash of the new archive.
#
# Targets:
#   GTest::gtest_main          GoogleTest, only when PDS_BUILD_TESTS is on
#   flatbuffers::flatbuffers   FlatBuffers runtime library
#   xxHash::xxhash             xxHash, header-only, only when PDS_WITH_XXHASH is on
#   BLAKE3::blake3             BLAKE3, only when PDS_WITH_BLAKE3 is on
#
# The libraries are pinned in src/cpp/cmake/PdsDependencies.cmake. The FlatBuffers source is also
# used by cmake/Pds.cmake, which builds the schema compiler flatc from it when CMake configures,
# because pdsc runs flatc then.

include_guard(GLOBAL)

# CTest runs the tests of this project and of the libraries that pdsc generates in it
if(PDS_BUILD_TESTS)
    enable_testing()
endif()

# GoogleTest, FlatBuffers, xxHash and BLAKE3. Their versions are pinned in the file that pdsc also
# copies into every C++ library it generates.
include("${CMAKE_CURRENT_LIST_DIR}/../src/cpp/cmake/PdsDependencies.cmake")
