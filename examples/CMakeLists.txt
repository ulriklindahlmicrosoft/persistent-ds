# The examples. pdsc writes the library of each example into its generated folder, next to its
# schema, where it is easy to read. The generated folders are ignored by git.

pds_add_library(example_minimal
    SCHEMAS minimal/minimal.pds
    OUTPUT_DIRECTORY minimal/generated
    TESTS
)

# The pds runtime is part of the first generated library, so its warnings are checked here
pds_set_warnings(pds)
pds_set_warnings(example_minimal)
set_target_properties(pds example_minimal PROPERTIES FOLDER "examples")

if(PDS_BUILD_TESTS)
    # The tests that pdsc generated for each example
    pds_set_warnings(example_minimal_tests)
    set_target_properties(example_minimal_tests PROPERTIES FOLDER "examples")

    # Builds the generated C++ project of an example on its own, and runs its generated tests,
    # which checks that it is self-contained. It uses the sources that this build downloaded, so
    # it needs no network.
    function(add_standalone_build_test Example)
        set(BuildOptions
            "-DPDS_WITH_XXHASH=${PDS_WITH_XXHASH}"
            "-DPDS_WITH_BLAKE3=${PDS_WITH_BLAKE3}"
            "-DFETCHCONTENT_SOURCE_DIR_GOOGLETEST=${googletest_SOURCE_DIR}"
            "-DFETCHCONTENT_SOURCE_DIR_FLATBUFFERS=${flatbuffers_SOURCE_DIR}"
        )
        if(PDS_WITH_XXHASH)
            list(APPEND BuildOptions "-DFETCHCONTENT_SOURCE_DIR_XXHASH=${xxhash_SOURCE_DIR}")
        endif()
        if(PDS_WITH_BLAKE3)
            list(APPEND BuildOptions "-DFETCHCONTENT_SOURCE_DIR_BLAKE3=${blake3_SOURCE_DIR}")
        endif()

        add_test(
            NAME ${Example}_standalone_build
            COMMAND "${CMAKE_CTEST_COMMAND}" --build-and-test
                    "${CMAKE_CURRENT_SOURCE_DIR}/${Example}/generated/cpp"
                    "${CMAKE_CURRENT_BINARY_DIR}/${Example}_standalone"
                    --build-generator "${CMAKE_GENERATOR}"
                    --build-options ${BuildOptions}
                    --test-command "${CMAKE_CTEST_COMMAND}" --output-on-failure
        )
    endfunction()

    add_standalone_build_test(minimal)
endif()
