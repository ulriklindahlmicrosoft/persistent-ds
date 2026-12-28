"""The C++ output of a .pds schema: the classes X, XEdit and XView, and Pack().

This module lists the output files and makes what their templates need; generator.py writes them.
For a schema <schema>.pds, the files are below cpp/<namespace>/, where the parts of the namespace
are folders:
    <schema>_pds.h, .cpp      the classes of each entity
    <schema>_packing.h, .cpp  the Pack() function of each entity

The FlatBuffers code, cpp/<schema>_generated.h, is written by flatc. See generator.py.
"""

import dataclasses
import pathlib

from pdsc import model
from pdsc.errors import SchemaError

# Field names that would give a C++ method with the same name as a member of the generated classes
ReservedFieldNames = {
    "type_name", "has_item_refs", "stored_type", "edit_type", "view_type", "read_only_type",
    "validate", "validate_stored",
}

# Which template writes which file, below cpp/<namespace>/
TemplateFileNames = {
    "cpp/pds.h.jinja": "{Stem}_pds.h",
    "cpp/pds.cpp.jinja": "{Stem}_pds.cpp",
    "cpp/packing.h.jinja": "{Stem}_packing.h",
    "cpp/packing.cpp.jinja": "{Stem}_packing.cpp",
}


@dataclasses.dataclass
class CppField:
    """One field, with the C++ code for each place it is used."""

    Name: str                   # as in the schema: snake_case, for example tex_coords
    PascalName: str             # for C++ methods, for example TexCoords
    Description: str
    StandardType: str           # the type as written in the schema, for example String
    ReadType: str               # the return type of the read-only and view classes
    EditType: str               # the type stored in the edit class
    ReadExpression: str         # reads the field in the read-only class
    CopyExpression: str         # copies the field from a read-only Root into the edit class
    PackExpression: str         # packs the field of an edit class Source into an offset
    MustBeStored: bool          # a None field that is not a scalar must be stored


@dataclasses.dataclass
class CppEntity:
    """One entity, with its fields in C++."""

    Name: str
    Description: str
    Fields: list[CppField]


def ToPascalCase(SnakeName: str) -> str:
    """Converts a field name such as tex_coords to TexCoords."""
    return "".join(Part.capitalize() for Part in SnakeName.split("_"))


def MakeStringField(Field: model.Field, PascalName: str) -> CppField:
    """Returns the C++ code of a field of one String."""
    return CppField(
        Name=Field.Name,
        PascalName=PascalName,
        Description=Field.Description,
        StandardType=str(Field.Type),
        ReadType="std::string_view",
        EditType="std::string",
        ReadExpression=f"pds::ReadString(Stored->{Field.Name}())",
        CopyExpression=f"std::string(Root.{PascalName}())",
        PackExpression=f"Builder.CreateString(Source.{PascalName}())",
        MustBeStored=True,
    )


# The function that makes the C++ code of each supported element type, in the None container
FieldMakers = {
    "String": MakeStringField,
}


def MakeField(Entity: model.Entity, Field: model.Field) -> CppField:
    """Returns the C++ code of a field."""
    if Field.Name in ReservedFieldNames:
        raise SchemaError(
            f"entity '{Entity.Name}', field '{Field.Name}': the name is reserved in the C++ code")
    return FieldMakers[Field.Type.Element](Field, ToPascalCase(Field.Name))


def MakeEntity(Entity: model.Entity) -> CppEntity:
    """Returns the C++ code of the fields of an entity."""
    Fields = [MakeField(Entity, Field) for Field in Entity.Fields]
    return CppEntity(Name=Entity.Name, Description=Entity.Description, Fields=Fields)


def GetIncludeDirectory(Schema: model.Schema) -> str:
    """Returns the folder of the generated files below cpp/: the parts of the namespace."""
    return "/".join(Schema.NamespaceParts)


def GetOutputFiles(Schema: model.Schema, OutputDirectory: pathlib.Path) -> dict[str, pathlib.Path]:
    """Returns the file that each template writes."""
    CppDirectory = OutputDirectory / "cpp" / GetIncludeDirectory(Schema)
    return {
        Template: CppDirectory / FileName.format(Stem=Schema.Stem)
        for Template, FileName in TemplateFileNames.items()
    }


def MakeContext(Schema: model.Schema) -> dict:
    """Returns what the C++ templates need. Raises SchemaError for names C++ cannot use."""
    return {
        "SchemaFileName": Schema.FileName,
        "Stem": Schema.Stem,
        "Namespace": Schema.Namespace,
        "CppNamespace": "::".join(Schema.NamespaceParts),
        "IncludeDirectory": GetIncludeDirectory(Schema),
        "Entities": [MakeEntity(Entity) for Entity in Schema.Entities],
    }
