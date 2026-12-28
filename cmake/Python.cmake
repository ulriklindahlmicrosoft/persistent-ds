# Creates the Python virtual environment of pds, and installs its packages.
#
# By default the environment is .venv at the repository root. It is the only Python environment
# of the project, so builds, tests and editors all use it. The packages are listed with pinned
# versions in requirements.txt at the repository root. They are installed again when that file
# changes.
#
# To use an existing environment instead, set PDS_PYTHON_EXECUTABLE to its Python interpreter.
# Then no .venv is created and nothing is installed; the packages must already be installed in it.
#
# Variables:
#   PDS_PYTHON_EXECUTABLE   The Python interpreter that runs pdsc and its tests

include_guard(GLOBAL)

set(PDS_PYTHON_EXECUTABLE "" CACHE FILEPATH
    "Python interpreter of an existing environment for pds. Empty: create .venv in the repository.")

set(PdsRequirementsFile "${CMAKE_CURRENT_LIST_DIR}/../requirements.txt")
cmake_path(NORMAL_PATH PdsRequirementsFile)

# Use an existing environment, and only check its Python version and packages
if(PDS_PYTHON_EXECUTABLE)
    if(NOT EXISTS "${PDS_PYTHON_EXECUTABLE}")
        message(FATAL_ERROR
            "PDS_PYTHON_EXECUTABLE is ${PDS_PYTHON_EXECUTABLE}, but that file does not exist.")
    endif()

    execute_process(
        COMMAND "${PDS_PYTHON_EXECUTABLE}" -c "import sys; sys.exit(sys.version_info < (3, 10))"
        RESULT_VARIABLE VersionResult
    )
    if(NOT VersionResult EQUAL 0)
        message(FATAL_ERROR "The Python of ${PDS_PYTHON_EXECUTABLE} is older than 3.10.")
    endif()

    # pytest is only needed when the tests are built
    set(RequiredModules "lark, jinja2")
    if(PDS_BUILD_TESTS)
        string(APPEND RequiredModules ", pytest")
    endif()

    execute_process(
        COMMAND "${PDS_PYTHON_EXECUTABLE}" -c "import ${RequiredModules}"
        RESULT_VARIABLE ImportResult
        OUTPUT_QUIET
        ERROR_QUIET
    )
    if(NOT ImportResult EQUAL 0)
        message(FATAL_ERROR
            "The Python environment of ${PDS_PYTHON_EXECUTABLE} does not have the packages of "
            "pds. Install them with: "
            "\"${PDS_PYTHON_EXECUTABLE}\" -m pip install -r \"${PdsRequirementsFile}\"")
    endif()

    message(STATUS "Using the Python environment of ${PDS_PYTHON_EXECUTABLE}")
    return()
endif()

find_package(Python3 3.10 REQUIRED COMPONENTS Interpreter)

set(PdsVenvDirectory "${CMAKE_CURRENT_LIST_DIR}/../.venv")
cmake_path(NORMAL_PATH PdsVenvDirectory)

# The interpreter is in Scripts on Windows, and in bin everywhere else.
# This normal variable hides the empty cache variable for the rest of the configure.
if(WIN32)
    set(PDS_PYTHON_EXECUTABLE "${PdsVenvDirectory}/Scripts/python.exe")
else()
    set(PDS_PYTHON_EXECUTABLE "${PdsVenvDirectory}/bin/python")
endif()

# Create the virtual environment, unless it already exists
if(NOT EXISTS "${PDS_PYTHON_EXECUTABLE}")
    message(STATUS "Creating the Python virtual environment ${PdsVenvDirectory}")
    execute_process(
        COMMAND "${Python3_EXECUTABLE}" -m venv "${PdsVenvDirectory}"
        RESULT_VARIABLE VenvResult
    )
    if(NOT VenvResult EQUAL 0)
        message(FATAL_ERROR
            "Could not create the Python virtual environment ${PdsVenvDirectory}. "
            "On Debian and Ubuntu, install the python3-venv package.")
    endif()
endif()

# Install the packages when the requirements have changed since the last install
file(SHA256 "${PdsRequirementsFile}" RequirementsHash)
set(InstalledHashFile "${PdsVenvDirectory}/pds-requirements.sha256")
set(InstalledHash "")
if(EXISTS "${InstalledHashFile}")
    file(READ "${InstalledHashFile}" InstalledHash)
endif()

if(NOT RequirementsHash STREQUAL InstalledHash)
    message(STATUS "Installing the Python packages of pds into ${PdsVenvDirectory}")
    execute_process(
        COMMAND "${PDS_PYTHON_EXECUTABLE}" -m pip install
                --disable-pip-version-check --quiet --requirement "${PdsRequirementsFile}"
        RESULT_VARIABLE PipResult
    )
    if(NOT PipResult EQUAL 0)
        message(FATAL_ERROR "Could not install the Python packages in ${PdsRequirementsFile}.")
    endif()
    file(WRITE "${InstalledHashFile}" "${RequirementsHash}")
endif()

# Configure again when the requirements change
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${PdsRequirementsFile}")
