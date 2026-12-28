# pds_add_library(): runs the generator pdsc on .pds schemas, and builds the generated C++ code.
#
#   pds_add_library(<target>
#       SCHEMAS <file.pds>...
#       [OUTPUT_DIRECTORY <directory>])
#
# Creates the static library <target> from the generated code, linked to the pds runtime library.
# pdsc writes one folder per output language to the output directory: fbs/ and cpp/. The default
# output directory is <target>_generated in the current binary directory. Code that uses the
# library includes the generated headers by namespace: "<namespace>/<schema>_pds.h", where the
# parts of the namespace are folders.
#
# pdsc runs again when a schema or pdsc itself changes. Which files it writes depends on the
# namespace of each schema, so CMake asks pdsc for them when it configures, and configures again
# when a schema changes.

include_guard(GLOBAL)

set(PdscDirectory "${CMAKE_CURRENT_LIST_DIR}/../src/pdsc")
cmake_path(NORMAL_PATH PdscDirectory)

# Runs pdsc as a module from src/, without writing __pycache__ folders into the source tree
set(PdscCommand
    "${CMAKE_COMMAND}" -E env "PYTHONPATH=${PdscDirectory}/.." PYTHONDONTWRITEBYTECODE=1
    "${PDS_PYTHON_EXECUTABLE}" -m pdsc
)

function(pds_add_library Target)
    cmake_parse_arguments(PARSE_ARGV 1 Argument "" "OUTPUT_DIRECTORY" "SCHEMAS")

    if(NOT Argument_SCHEMAS)
        message(FATAL_ERROR "pds_add_library(${Target}) has no SCHEMAS.")
    endif()

    set(OutputDirectory "${CMAKE_CURRENT_BINARY_DIR}/${Target}_generated")
    if(Argument_OUTPUT_DIRECTORY)
        cmake_path(ABSOLUTE_PATH Argument_OUTPUT_DIRECTORY OUTPUT_VARIABLE OutputDirectory)
    endif()

    # pdsc itself: a change to it generates the code again
    file(GLOB PdscFiles CONFIGURE_DEPENDS
        "${PdscDirectory}/*.py"
        "${PdscDirectory}/pds.lark"
        "${PdscDirectory}/templates/*/*.jinja"
    )

    set(AllOutputFiles "")
    foreach(Schema IN LISTS Argument_SCHEMAS)
        cmake_path(ABSOLUTE_PATH Schema OUTPUT_VARIABLE SchemaFile)
        cmake_path(GET SchemaFile FILENAME SchemaName)

        # Ask pdsc which files it writes. The flatc path is not used when listing.
        execute_process(
            COMMAND ${PdscCommand} --list-outputs --output "${OutputDirectory}" --flatc flatc
                    "${SchemaFile}"
            OUTPUT_VARIABLE OutputList
            ERROR_VARIABLE ErrorText
            RESULT_VARIABLE ListResult
            OUTPUT_STRIP_TRAILING_WHITESPACE
        )
        if(NOT ListResult EQUAL 0)
            message(FATAL_ERROR "pdsc could not read ${SchemaFile}:\n${ErrorText}")
        endif()
        string(REPLACE "\n" ";" OutputFiles "${OutputList}")
        set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${SchemaFile}")

        add_custom_command(
            OUTPUT ${OutputFiles}
            COMMAND ${PdscCommand} --output "${OutputDirectory}"
                    --flatc "$<TARGET_FILE:flatbuffers::flatc>" "${SchemaFile}"
            DEPENDS "${SchemaFile}" ${PdscFiles} flatbuffers::flatc
            COMMENT "Generating the pds code for ${SchemaName}"
            VERBATIM
        )
        list(APPEND AllOutputFiles ${OutputFiles})
    endforeach()

    add_library(${Target} STATIC ${Argument_SCHEMAS} ${AllOutputFiles})
    target_include_directories(${Target} PUBLIC "${OutputDirectory}/cpp")
    target_link_libraries(${Target} PUBLIC pds::pds)
endfunction()
