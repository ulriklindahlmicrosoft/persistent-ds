"""The command line of pdsc: python -m pdsc --output <directory> <schema.pds>..."""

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
        description="Generates the FlatBuffers schema and the code of .pds schemas.",
    )
    Arguments.add_argument("schemas", nargs="+", type=pathlib.Path, help="the .pds files to read")
    Arguments.add_argument(
        "--output", required=True, type=pathlib.Path,
        help="the directory to write to, with one folder per output language")
    Arguments.add_argument(
        "--flatc", type=pathlib.Path,
        help="the flatc program, to write the FlatBuffers code. Without it, flatc is not run.")
    Arguments.add_argument(
        "--list-outputs", action="store_true",
        help="only print the files that would be written, one per line, and write nothing")
    return Arguments.parse_args()


def Main() -> int:
    Options = ReadArguments()

    for SchemaFile in Options.schemas:
        try:
            if Options.list_outputs:
                Schema = generator.ReadSchemaFile(SchemaFile)
                RunsFlatc = Options.flatc is not None
                for OutputFile in generator.ListOutputFiles(Schema, Options.output, RunsFlatc):
                    print(OutputFile.as_posix())
            else:
                generator.Generate(SchemaFile, Options.output, Options.flatc)
        except (SchemaError, GenerationError) as Error:
            print(f"{SchemaFile}: error: {Error}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(Main())
