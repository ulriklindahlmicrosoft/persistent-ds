# The examples. pdsc writes the code of each example into its generated folder, next to its
# schema, where it is easy to read. The generated folders are ignored by git.

pds_add_library(example_minimal
    SCHEMAS minimal/minimal.pds
    OUTPUT_DIRECTORY minimal/generated
)
pds_set_warnings(example_minimal)
set_target_properties(example_minimal PROPERTIES FOLDER "examples")

# Tests that use the generated code of each example
if(PDS_BUILD_TESTS)
    add_executable(examples_test
        minimal/minimal_test.cpp
    )
    target_link_libraries(examples_test PRIVATE example_minimal GTest::gtest_main)
    pds_set_warnings(examples_test)
    set_target_properties(examples_test PROPERTIES FOLDER "examples")

    include(GoogleTest)
    gtest_discover_tests(examples_test)
endif()
