"""The C++ output: a self-contained CMake library in the folder cpp/.

    cpp/CMakeLists.txt                          the library, and the pds runtime library
    cpp/pds/                                    the pds runtime, copied from src/cpp/pds/
    cpp/pds/header_generated.h                  written by flatc from fbs/pds/header.fbs
    cpp/<schema>_generated.h                    written by flatc from fbs/<schema>.fbs
    cpp/<namespace>/<schema>_pds.h, .cpp        the classes X, XEdit and XView of each entity
    cpp/<namespace>/<schema>_packing.h, .cpp    the Pack() function of each entity

The parts of the namespace are folders. The library only needs FlatBuffers, and xxHash or BLAKE3.
"""

import dataclasses
import pathlib
import re

from pdsc import fbs
from pdsc import model
from pdsc.errors import GenerationError
from pdsc.errors import SchemaError
from pdsc.outputs import CopiedFile
from pdsc.outputs import RenderedFile
from pdsc.outputs import SourceDirectory

RuntimeDirectory = SourceDirectory / "cpp" / "pds"

# Field names that would give a C++ method with the same name as a member of the generated classes
ReservedFieldNames = {
    "type_name", "has_item_refs", "stored_type", "edit_type", "view_type", "read_only_type",
    "validate", "validate_stored",
}

# Which template writes which file of each schema, below cpp/<namespace>/
SchemaTemplateFileNames = {
    "cpp/pds.h.jinja": "{Stem}_pds.h",
    "cpp/pds.cpp.jinja": "{Stem}_pds.cpp",
    "cpp/packing.h.jinja": "{Stem}_packing.h",
    "cpp/packing.cpp.jinja": "{Stem}_packing.cpp",
}

# A library name must work as a CMake target name
LibraryNamePattern = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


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
    """Returns the folder of the files of a schema below cpp/: the parts of the namespace."""
    return "/".join(Schema.NamespaceParts)


def GetFlatcRuns(Schemas: list[model.Schema], OutputDirectory: pathlib.Path) -> list[tuple]:
    """Returns each .fbs file that flatc compiles, with the folder it writes the C++ code to."""
    CppDirectory = OutputDirectory / "cpp"
    Runs = [(fbs.GetHeaderFile(OutputDirectory), CppDirectory / "pds")]
    Runs += [(fbs.GetSchemaFile(Schema, OutputDirectory), CppDirectory) for Schema in Schemas]
    return Runs


def MakeFiles(
    Schemas: list[model.Schema],
    LibraryName: str,
    OutputDirectory: pathlib.Path,
) -> list[RenderedFile | CopiedFile]:
    """Returns every file of the cpp/ folder, except the files that flatc writes.

    Raises SchemaError for names that C++ cannot use.
    """
    if not LibraryNamePattern.fullmatch(LibraryName):
        raise GenerationError(
            f"the library name '{LibraryName}' must be letters, digits and _, and not start "
            "with a digit")

    CppDirectory = OutputDirectory / "cpp"
    Files: list[RenderedFile | CopiedFile] = []

    # The pds runtime library, copied unchanged
    RuntimeFiles = ["pds/header_generated.h"]
    for Source in sorted(RuntimeDirectory.iterdir()):
        Files.append(CopiedFile(Source, CppDirectory / "pds" / Source.name))
        RuntimeFiles.append(f"pds/{Source.name}")

    # The classes and Pack() functions of the entities of each schema
    LibraryFiles = []
    for Schema in Schemas:
        try:
            Entities = [MakeEntity(Entity) for Entity in Schema.Entities]
        except SchemaError as Error:
            raise SchemaError(f"{Schema.SourceFile}: {Error}") from None

        Context = {
            "SchemaFileName": Schema.FileName,
            "Stem": Schema.Stem,
            "Namespace": Schema.Namespace,
            "CppNamespace": "::".join(Schema.NamespaceParts),
            "IncludeDirectory": GetIncludeDirectory(Schema),
            "Entities": Entities,
        }
        LibraryFiles.append(f"{Schema.Stem}_generated.h")
        for Template, FileNamePattern in SchemaTemplateFileNames.items():
            FileName = f"{GetIncludeDirectory(Schema)}/{FileNamePattern.format(Stem=Schema.Stem)}"
            Files.append(RenderedFile(Template, Context, CppDirectory / FileName))
            LibraryFiles.append(FileName)

    # The CMake file of the library
    Context = {
        "SchemaFileNames": [Schema.FileName for Schema in Schemas],
        "LibraryName": LibraryName,
        "RuntimeFiles": sorted(RuntimeFiles),
        "LibraryFiles": LibraryFiles,
    }
    Files.append(RenderedFile("cpp/CMakeLists.txt.jinja", Context, CppDirectory / "CMakeLists.txt"))

    return Files
