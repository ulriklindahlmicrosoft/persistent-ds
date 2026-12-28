# The generator pdsc. It is Python code, so there is nothing to build; this registers its tests.

if(PDS_BUILD_TESTS)
    add_test(
        NAME pdsc_tests
        COMMAND "${PDS_PYTHON_EXECUTABLE}" -m pytest -p no:cacheprovider
        WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
    )

    # Keep the source tree clean: no __pycache__ folders. Give the tests flatc, for complete output.
    set_tests_properties(pdsc_tests PROPERTIES
        ENVIRONMENT "PYTHONDONTWRITEBYTECODE=1;PDS_FLATC=${PDS_FLATC_EXECUTABLE}"
    )
endif()
