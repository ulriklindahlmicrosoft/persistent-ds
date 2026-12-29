"""The files that pdsc writes, and how it writes them.

Every output language describes its files as RenderedFile and CopiedFile objects. generator.py
writes them all, after every check has passed. A file is only written when its contents change, so
a build that runs pdsc again only compiles what changed.
"""

import dataclasses
import pathlib

# The folder above src/pdsc: the code of pds that pdsc copies into the libraries it generates
SourceDirectory = pathlib.Path(__file__).resolve().parent.parent


@dataclasses.dataclass(frozen=True)
class LibraryOptions:
    """What pdsc generates for a library, besides the code of its schemas."""

    Name: str                   # the name of the library, and of its CMake target
    WithTests: bool = False     # also write GoogleTest tests of the C++ library


@dataclasses.dataclass
class RenderedFile:
    """A file written from a Jinja2 template."""

    Template: str               # relative to the templates folder, for example cpp/pds.h.jinja
    Context: dict               # the values the template uses
    Path: pathlib.Path          # the file to write


@dataclasses.dataclass
class CopiedFile:
    """A file copied unchanged from src/."""

    Source: pathlib.Path
    Path: pathlib.Path


def WriteIfChanged(Path: pathlib.Path, Contents: bytes) -> None:
    """Writes a file, unless it already has these contents."""
    if Path.is_file() and Path.read_bytes() == Contents:
        return
    Path.parent.mkdir(parents=True, exist_ok=True)
    Path.write_bytes(Contents)
