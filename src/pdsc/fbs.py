"""The FlatBuffers schema output of a .pds schema: fbs/<schema>.fbs.

This module lists the output file and makes what its template needs; generator.py writes it.
The .fbs file defines how the entities are stored. Any FlatBuffers implementation, such as flatc,
can use it to read pds files without pds.
"""

import dataclasses
import pathlib

from pdsc import model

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


def GetOutputFiles(Schema: model.Schema, OutputDirectory: pathlib.Path) -> dict[str, pathlib.Path]:
    """Returns the file that each template writes: only the .fbs file."""
    return {"fbs/schema.fbs.jinja": OutputDirectory / "fbs" / f"{Schema.Stem}.fbs"}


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


def MakeContext(Schema: model.Schema) -> dict:
    """Returns what the .fbs template needs."""
    return {
        "SchemaFileName": Schema.FileName,
        "Namespace": Schema.Namespace,
        "Tables": [MakeTable(Entity) for Entity in Schema.Entities],
    }
