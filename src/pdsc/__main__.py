"""The command line of pdsc:

    python -m pdsc --library <name> --output <directory> [--language <language>]...
                   [--flatc <flatc>] [--tests] <schema.pds>...
"""

import argparse
import pathlib
import sys

from pdsc import generator
from pdsc.errors import GenerationError
from pdsc.errors import SchemaError


def ReadArguments() -> argparse.Namespace:
    """Reads the command line arguments."""
    Arguments = argparse.ArgumentParser(
        prog="pdsc",
        description="Generates a self-contained library, with one folder per output language, "
                    "from .pds schemas.",
    )
    Arguments.add_argument("schemas", nargs="+", type=pathlib.Path, help="the .pds files to read")
    Arguments.add_argument(
        "--library", required=True,
        help="the name of the library, used as the name of its CMake target")
    Arguments.add_argument(
        "--output", required=True, type=pathlib.Path,
        help="the directory to write to, with one folder per output language")
    Arguments.add_argument(
        "--language", action="append", choices=list(generator.Languages), dest="languages",
        help="an output language to write, in its own folder of the output directory. Give it "
             "more than once for more languages. Without it, every language is written.")
    Arguments.add_argument(
        "--flatc", type=pathlib.Path,
        help="the flatc program, to write the FlatBuffers code. Without it, the C++ project is "
             "not complete.")
    Arguments.add_argument(
        "--tests", action="store_true",
        help="also write GoogleTest tests of the C++ library, which CTest runs when the C++ "
             "project is built with PDS_BUILD_TESTS on")
    return Arguments.parse_args()


def Main() -> int:
    Options = ReadArguments()
    try:
        generator.Generate(
            Options.schemas, Options.library, Options.output, Options.flatc, Options.languages,
            Options.tests)
    except (SchemaError, GenerationError) as Error:
        print(f"pdsc: error: {Error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(Main())
