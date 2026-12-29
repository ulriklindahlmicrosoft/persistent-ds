# pds_add_library(): runs the generator pdsc on .pds schemas, and adds the C++ library it writes.
#
#   pds_add_library(<target>
#       SCHEMAS <file.pds>...
#       [OUTPUT_DIRECTORY <directory>]
#       [TESTS])
#
# pdsc writes a self-contained library to the output directory, with one folder per output
# language: fbs/ and cpp/. The default output directory is <target>_generated in the current
# binary directory. The cpp/ folder is a CMake library named <target>, which this function adds
# with add_subdirectory(). Code that uses it includes the classes of an entity with
# <namespace/Entity.h>, and its packing with <namespace_packing/EntityPacking.h>, where the parts
# of the namespace are folders.
#
# With TESTS, pdsc also writes GoogleTest tests of the entities into cpp/tests/. They are built as
# <target>_tests when PDS_BUILD_TESTS is on, and CTest runs them.
#
# pdsc runs when CMake configures, so the files of the library are known. CMake configures again
# when a schema, pdsc, or the pds runtime in src/ changes.
#
# pdsc runs flatc. Set PDS_FLATC_EXECUTABLE to use an installed flatc. When it is empty, flatc is
# built once from the downloaded FlatBuffers source, when CMake configures for the first time.
#
# Variables:
#   PDS_FLATC_EXECUTABLE   The flatc program that pdsc runs

include_guard(GLOBAL)

set(PdsSourceDirectory "${CMAKE_CURRENT_LIST_DIR}/../src")
cmake_path(NORMAL_PATH PdsSourceDirectory)

# Runs pdsc as a module from src/, without writing __pycache__ folders into the source tree
set(PdscCommand
    "${CMAKE_COMMAND}" -E env "PYTHONPATH=${PdsSourceDirectory}" PYTHONDONTWRITEBYTECODE=1
    "${PDS_PYTHON_EXECUTABLE}" -m pdsc
)

set(PDS_FLATC_EXECUTABLE "" CACHE FILEPATH
    "flatc for pdsc. Empty: build it from the downloaded FlatBuffers source.")

# Builds flatc in its own build folder, the first time CMake configures
if(NOT PDS_FLATC_EXECUTABLE)
    set(FlatcBuildDirectory "${CMAKE_BINARY_DIR}/pds_flatc")
    set(FlatcProgramDirectory "${FlatcBuildDirectory}/bin")

    # This normal variable hides the empty cache variable for the rest of the configure
    set(PDS_FLATC_EXECUTABLE "${FlatcProgramDirectory}/flatc${CMAKE_EXECUTABLE_SUFFIX}")

    if(NOT EXISTS "${PDS_FLATC_EXECUTABLE}")
        message(STATUS "Building flatc for pdsc in ${FlatcBuildDirectory}")

        set(GeneratorArguments -G "${CMAKE_GENERATOR}")
        if(CMAKE_GENERATOR_PLATFORM)
            list(APPEND GeneratorArguments -A "${CMAKE_GENERATOR_PLATFORM}")
        endif()

        execute_process(
            COMMAND "${CMAKE_COMMAND}" -S "${flatbuffers_SOURCE_DIR}" -B "${FlatcBuildDirectory}"
                    ${GeneratorArguments}
                    -DCMAKE_BUILD_TYPE=Release
                    -DFLATBUFFERS_BUILD_TESTS=OFF
                    -DFLATBUFFERS_BUILD_FLATLIB=OFF
                    -DFLATBUFFERS_BUILD_FLATHASH=OFF
                    -DFLATBUFFERS_INSTALL=OFF
                    "-DCMAKE_RUNTIME_OUTPUT_DIRECTORY=${FlatcProgramDirectory}"
                    "-DCMAKE_RUNTIME_OUTPUT_DIRECTORY_RELEASE=${FlatcProgramDirectory}"
            OUTPUT_VARIABLE BuildOutput
            ERROR_VARIABLE BuildOutput
            RESULT_VARIABLE BuildResult
        )
        if(BuildResult EQUAL 0)
            execute_process(
                COMMAND "${CMAKE_COMMAND}" --build "${FlatcBuildDirectory}" --config Release
                        --target flatc --parallel
                OUTPUT_VARIABLE BuildOutput
                ERROR_VARIABLE BuildOutput
                RESULT_VARIABLE BuildResult
            )
        endif()
        if(NOT BuildResult EQUAL 0 OR NOT EXISTS "${PDS_FLATC_EXECUTABLE}")
            message(FATAL_ERROR "Could not build flatc for pdsc:\n${BuildOutput}")
        endif()
    endif()
endif()

# The files that pdsc reads: a change to one of them configures again
file(GLOB_RECURSE PdscFiles CONFIGURE_DEPENDS
    "${PdsSourceDirectory}/pdsc/*.py"
    "${PdsSourceDirectory}/pdsc/*.lark"
    "${PdsSourceDirectory}/pdsc/*.jinja"
    "${PdsSourceDirectory}/cpp/*"
    "${PdsSourceDirectory}/fbs/*"
)
list(FILTER PdscFiles EXCLUDE REGEX "/pdsc/tests/")

function(pds_add_library Target)
    cmake_parse_arguments(PARSE_ARGV 1 Argument "TESTS" "OUTPUT_DIRECTORY" "SCHEMAS")

    if(NOT Argument_SCHEMAS)
        message(FATAL_ERROR "pds_add_library(${Target}) has no SCHEMAS.")
    endif()

    set(OutputDirectory "${CMAKE_CURRENT_BINARY_DIR}/${Target}_generated")
    if(Argument_OUTPUT_DIRECTORY)
        cmake_path(ABSOLUTE_PATH Argument_OUTPUT_DIRECTORY OUTPUT_VARIABLE OutputDirectory)
    endif()

    set(SchemaFiles "")
    foreach(Schema IN LISTS Argument_SCHEMAS)
        cmake_path(ABSOLUTE_PATH Schema OUTPUT_VARIABLE SchemaFile)
        list(APPEND SchemaFiles "${SchemaFile}")
    endforeach()

    set(TestsArgument "")
    if(Argument_TESTS)
        set(TestsArgument --tests)
    endif()

    # Generate the library. pdsc only writes the files that changed.
    message(STATUS "Generating the pds library ${Target} in ${OutputDirectory}")
    execute_process(
        COMMAND ${PdscCommand} --library "${Target}" --output "${OutputDirectory}"
                --flatc "${PDS_FLATC_EXECUTABLE}" ${TestsArgument} ${SchemaFiles}
        ERROR_VARIABLE ErrorText
        RESULT_VARIABLE GenerateResult
    )
    if(NOT GenerateResult EQUAL 0)
        message(FATAL_ERROR "pdsc could not generate the library ${Target}:\n${ErrorText}")
    endif()

    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${SchemaFiles} ${PdscFiles})

    add_subdirectory("${OutputDirectory}/cpp" "${CMAKE_CURRENT_BINARY_DIR}/${Target}_cpp")
endfunction()
