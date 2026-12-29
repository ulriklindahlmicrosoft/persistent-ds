"""The FlatBuffers output: a self-contained folder fbs/ with every schema of a library.

    fbs/pds/header.fbs  the header of every entity file, copied from src/fbs/header.fbs
    fbs/<schema>.fbs    the tables of the entities of each .pds schema

With these files, any FlatBuffers implementation, such as flatc, can read pds files without pds.
"""

import dataclasses
import pathlib

from pdsc import model
from pdsc.outputs import CopiedFile
from pdsc.outputs import LibraryOptions
from pdsc.outputs import RenderedFile
from pdsc.outputs import SourceDirectory

HeaderSchema = SourceDirectory / "fbs" / "header.fbs"

# The FlatBuffers type of each supported element type, in the None container
FbsElementTypes = {
    "String": "string",
}


@dataclasses.dataclass
class FbsField:
    """One field, as it is written in the .fbs file."""

    Name: str
    Description: str
    FbsType: str


@dataclasses.dataclass
class FbsTable:
    """One entity, as a table in the .fbs file."""

    Name: str
    Description: str
    Fields: list[FbsField]


def GetHeaderFile(OutputDirectory: pathlib.Path) -> pathlib.Path:
    """Returns the path of the copied header schema."""
    return OutputDirectory / "fbs" / "pds" / "header.fbs"


def GetSchemaFile(Schema: model.Schema, OutputDirectory: pathlib.Path) -> pathlib.Path:
    """Returns the path of the .fbs file of a schema."""
    return OutputDirectory / "fbs" / f"{Schema.Stem}.fbs"


def MakeTable(Entity: model.Entity) -> FbsTable:
    """Returns the table of an entity."""
    Fields = [
        FbsField(
            Name=Field.Name,
            Description=Field.Description,
            FbsType=FbsElementTypes[Field.Type.Element],
        )
        for Field in Entity.Fields
    ]
    return FbsTable(Name=Entity.Name, Description=Entity.Description, Fields=Fields)


def MakeFiles(
    Schemas: list[model.Schema],
    Library: LibraryOptions,
    OutputDirectory: pathlib.Path,
) -> list[RenderedFile | CopiedFile]:
    """Returns every file of the fbs/ folder. The library options do not change it."""
    Files: list[RenderedFile | CopiedFile] = [
        CopiedFile(HeaderSchema, GetHeaderFile(OutputDirectory)),
    ]

    for Schema in Schemas:
        Context = {
            "SchemaFileName": Schema.FileName,
            "Namespace": Schema.Namespace,
            "Tables": [MakeTable(Entity) for Entity in Schema.Entities],
        }
        OutputFile = GetSchemaFile(Schema, OutputDirectory)
        Files.append(RenderedFile("fbs/schema.fbs.jinja", Context, OutputFile))

    return Files
