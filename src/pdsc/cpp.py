"""The C++ output: a self-contained CMake project in the folder cpp/, which builds one library.

    cpp/CMakeLists.txt                          the project: the library, and the pds runtime
    cpp/cmake/PdsDependencies.cmake             gets FlatBuffers and the hash libraries
    cpp/pds/                                    the pds runtime, copied from src/cpp/pds/
    cpp/pds/header_generated.h                  written by flatc from fbs/pds/header.fbs
    cpp/<schema>_generated.h                    written by flatc from fbs/<schema>.fbs
    cpp/<namespace>/<Entity>.h, .cpp            the classes X, XEdit and XView of one entity
    cpp/<namespace>_packing/<Entity>Packing.h, .cpp
                                                the Pack() function of one entity
    cpp/tests/StoreTest.h                       with --tests: the fixture of the tests
    cpp/tests/<namespace>/<Entity>Test.cpp      with --tests: the GoogleTest tests of one entity

The parts of the namespace are folders, and the packing folder is next to the last one. Packing
writes FlatBuffers, the storage format, so it is kept apart from the classes that users read and
edit. Files include each other with <> through the include directory of the project, and with ""
only when the file is in the same folder. The project builds on its own: it downloads the pinned
versions of FlatBuffers and the hash libraries, unless they already exist as CMake targets. It can
also be added to another project with add_subdirectory().
"""

import dataclasses
import pathlib
import re

from pdsc import fbs
from pdsc import model
from pdsc.errors import GenerationError
from pdsc.errors import SchemaError
from pdsc.outputs import CopiedFile
from pdsc.outputs import LibraryOptions
from pdsc.outputs import RenderedFile
from pdsc.outputs import SourceDirectory

RuntimeDirectory = SourceDirectory / "cpp" / "pds"
DependenciesFile = SourceDirectory / "cpp" / "cmake" / "PdsDependencies.cmake"
StoreTestFile = SourceDirectory / "cpp" / "tests" / "StoreTest.h"

# Field names that would give a C++ method with the same name as a member of the generated classes
ReservedFieldNames = {
    "type_name", "has_item_refs", "stored_type", "edit_type", "view_type", "read_only_type",
    "validate", "validate_stored",
}

# Which template writes which file of each entity, below cpp/
EntityTemplateFileNames = {
    "cpp/entity.h.jinja": "{IncludeDirectory}/{Entity}.h",
    "cpp/entity.cpp.jinja": "{IncludeDirectory}/{Entity}.cpp",
    "cpp/packing.h.jinja": "{PackingDirectory}/{Entity}Packing.h",
    "cpp/packing.cpp.jinja": "{PackingDirectory}/{Entity}Packing.cpp",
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
    TestValue: str              # a value for the field in the edit class, used by the tests
    ChangedTestValue: str       # another value, which must give the entity another hash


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
        TestValue=f'"Test {Field.Name}"',
        ChangedTestValue=f'"Changed {Field.Name}"',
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
    """Returns the folder of the entity classes below cpp/: the parts of the namespace."""
    return "/".join(Schema.NamespaceParts)


def GetPackingDirectory(Schema: model.Schema) -> str:
    """Returns the folder of the packing files below cpp/: next to the folder of the classes."""
    return GetIncludeDirectory(Schema) + "_packing"


def GetFlatcRuns(Schemas: list[model.Schema], OutputDirectory: pathlib.Path) -> list[tuple]:
    """Returns each .fbs file that flatc compiles, with the folder it writes the C++ code to."""
    CppDirectory = OutputDirectory / "cpp"
    Runs = [(fbs.GetHeaderFile(OutputDirectory), CppDirectory / "pds")]
    Runs += [(fbs.GetSchemaFile(Schema, OutputDirectory), CppDirectory) for Schema in Schemas]
    return Runs


def MakeFiles(
    Schemas: list[model.Schema],
    Library: LibraryOptions,
    OutputDirectory: pathlib.Path,
) -> list[RenderedFile | CopiedFile]:
    """Returns every file of the cpp/ folder, except the files that flatc writes.

    Raises SchemaError for names that C++ cannot use.
    """
    if not LibraryNamePattern.fullmatch(Library.Name):
        raise GenerationError(
            f"the library name '{Library.Name}' must be letters, digits and _, and not start "
            "with a digit")

    CppDirectory = OutputDirectory / "cpp"
    Files: list[RenderedFile | CopiedFile] = []

    # The dependencies and the pds runtime library, copied unchanged
    Files.append(CopiedFile(DependenciesFile, CppDirectory / "cmake" / DependenciesFile.name))
    RuntimeFiles = ["pds/header_generated.h"]
    for Source in sorted(RuntimeDirectory.iterdir()):
        Files.append(CopiedFile(Source, CppDirectory / "pds" / Source.name))
        RuntimeFiles.append(f"pds/{Source.name}")

    # The fixture of the tests, copied unchanged
    TestFiles = []
    if Library.WithTests:
        Files.append(CopiedFile(StoreTestFile, CppDirectory / "tests" / StoreTestFile.name))
        TestFiles.append(f"tests/{StoreTestFile.name}")

    # The classes and the Pack() function of each entity, and its tests
    LibraryFiles = []
    for Schema in Schemas:
        try:
            Entities = [MakeEntity(Entity) for Entity in Schema.Entities]
        except SchemaError as Error:
            raise SchemaError(f"{Schema.SourceFile}: {Error}") from None

        LibraryFiles.append(f"{Schema.Stem}_generated.h")
        for Entity in Entities:
            Context = {
                "SchemaFileName": Schema.FileName,
                "Stem": Schema.Stem,
                "Namespace": Schema.Namespace,
                "CppNamespace": "::".join(Schema.NamespaceParts),
                "IncludeDirectory": GetIncludeDirectory(Schema),
                "PackingDirectory": GetPackingDirectory(Schema),
                "TestSuiteName": "".join(Part.capitalize() for Part in Schema.NamespaceParts)
                                 + Entity.Name + "Test",
                "Entity": Entity,
            }
            for Template, FileNamePattern in EntityTemplateFileNames.items():
                FileName = FileNamePattern.format(
                    IncludeDirectory=GetIncludeDirectory(Schema),
                    PackingDirectory=GetPackingDirectory(Schema),
                    Entity=Entity.Name,
                )
                Files.append(RenderedFile(Template, Context, CppDirectory / FileName))
                LibraryFiles.append(FileName)

            if Library.WithTests:
                FileName = f"tests/{GetIncludeDirectory(Schema)}/{Entity.Name}Test.cpp"
                Files.append(
                    RenderedFile("cpp/entity_test.cpp.jinja", Context, CppDirectory / FileName))
                TestFiles.append(FileName)

    # The CMake file of the library
    Context = {
        "SchemaFileNames": [Schema.FileName for Schema in Schemas],
        "LibraryName": Library.Name,
        "RuntimeFiles": sorted(RuntimeFiles),
        "LibraryFiles": LibraryFiles,
        "WithTests": Library.WithTests,
        "TestFiles": TestFiles,
    }
    Files.append(RenderedFile("cpp/CMakeLists.txt.jinja", Context, CppDirectory / "CMakeLists.txt"))

    return Files
