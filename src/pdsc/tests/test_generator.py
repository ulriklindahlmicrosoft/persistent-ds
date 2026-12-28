"""Tests of the generator: the model, the libraries it writes, and its errors."""

import os
import pathlib
import re
import subprocess
import sys

import pytest

from pdsc import generator
from pdsc import model
from pdsc import parser
from pdsc.errors import GenerationError
from pdsc.errors import SchemaError

PdscDirectory = pathlib.Path(__file__).resolve().parent.parent
SourceDirectory = PdscDirectory.parent
ExamplesDirectory = SourceDirectory.parent / "examples"

ExampleSchemas = sorted(ExamplesDirectory.glob("*/*.pds"))

# The flatc program, given by CTest. Tests that need it are skipped without it.
FlatcFile = pathlib.Path(os.environ["PDS_FLATC"]) if os.environ.get("PDS_FLATC") else None
NeedsFlatc = pytest.mark.skipif(FlatcFile is None, reason="PDS_FLATC is not set")

# The files that flatc writes
FlatcFileNames = {"pds/header_generated.h", "test_generated.h"}


def WriteSchema(Directory: pathlib.Path, Text: str, FileName: str = "test.pds") -> pathlib.Path:
    """Writes the text of a schema to a file in a directory, and returns the file."""
    Directory.mkdir(parents=True, exist_ok=True)
    SchemaFile = Directory / FileName
    SchemaFile.write_text(Text, encoding="utf-8")
    return SchemaFile


def ReadModel(Text: str) -> model.Schema:
    """Returns the model of the text of a schema."""
    return model.ReadSchema(parser.ParseSchema(Text), pathlib.Path("test.pds"))


def ListFiles(Directory: pathlib.Path) -> set[str]:
    """Returns every file below a directory, relative to it."""
    Files = [Path for Path in Directory.rglob("*") if Path.is_file()]
    return {Path.relative_to(Directory).as_posix() for Path in Files}


def ReadCMakeFiles(CMakeFile: pathlib.Path) -> set[str]:
    """Returns the source files that a generated CMakeLists.txt lists."""
    Text = CMakeFile.read_text(encoding="utf-8")
    return set(re.findall(r"^\s+([\w/]+\.(?:h|cpp))$", Text, flags=re.MULTILINE))


@pytest.fixture
def SceneLibrary(tmp_path) -> pathlib.Path:
    """Generates the library of a schema with a two-part namespace, without flatc."""
    SchemaFile = WriteSchema(tmp_path, "namespace game.world; entity Scene { name: String; }")
    OutputDirectory = tmp_path / "output"
    generator.Generate([SchemaFile], "scene", OutputDirectory, FlatcFile=None)
    return OutputDirectory


@pytest.mark.parametrize(
    "SchemaFile",
    ExampleSchemas,
    ids=[SchemaFile.parent.name for SchemaFile in ExampleSchemas],
)
def TestExampleSchemaIsGenerated(SchemaFile, tmp_path):
    generator.Generate([SchemaFile], "example", tmp_path, FlatcFile=None)

    assert (tmp_path / "fbs" / f"{SchemaFile.stem}.fbs").is_file()
    assert (tmp_path / "cpp" / "CMakeLists.txt").is_file()


def TestLibraryHasOneFolderPerLanguage(SceneLibrary):
    Runtime = {f"cpp/pds/{Path.name}" for Path in (SourceDirectory / "cpp" / "pds").iterdir()}

    assert ListFiles(SceneLibrary) == Runtime | {
        "fbs/pds/header.fbs",
        "fbs/test.fbs",
        "cpp/CMakeLists.txt",
        "cpp/game/world/test_pds.h",
        "cpp/game/world/test_pds.cpp",
        "cpp/game/world/test_packing.h",
        "cpp/game/world/test_packing.cpp",
    }


def TestUnchangingCodeIsCopiedFromSource(SceneLibrary):
    for Source in (SourceDirectory / "cpp" / "pds").iterdir():
        assert (SceneLibrary / "cpp" / "pds" / Source.name).read_bytes() == Source.read_bytes()

    HeaderSchema = SourceDirectory / "fbs" / "header.fbs"
    assert (SceneLibrary / "fbs" / "pds" / "header.fbs").read_bytes() == HeaderSchema.read_bytes()


def TestCMakeFileListsEveryCppFile(SceneLibrary):
    CppDirectory = SceneLibrary / "cpp"
    CodeFiles = {Name for Name in ListFiles(CppDirectory) if Name.endswith((".h", ".cpp"))}

    assert ReadCMakeFiles(CppDirectory / "CMakeLists.txt") == CodeFiles | FlatcFileNames


def TestCMakeFileNamesTheLibraryTarget(SceneLibrary):
    Text = (SceneLibrary / "cpp" / "CMakeLists.txt").read_text(encoding="utf-8")

    assert "add_library(scene STATIC" in Text
    assert "target_link_libraries(scene PUBLIC pds::pds)" in Text


def TestUnchangedFilesAreNotWrittenAgain(tmp_path):
    SchemaFile = WriteSchema(tmp_path, "namespace a; entity A { name: String; }")
    OutputDirectory = tmp_path / "output"
    generator.Generate([SchemaFile], "a", OutputDirectory, FlatcFile=None)

    # Give every file an old time, and generate again
    OldTime = 1_000_000_000
    Files = [Path for Path in OutputDirectory.rglob("*") if Path.is_file()]
    for Path in Files:
        os.utime(Path, (OldTime, OldTime))
    generator.Generate([SchemaFile], "a", OutputDirectory, FlatcFile=None)

    assert all(Path.stat().st_mtime == OldTime for Path in Files)


@NeedsFlatc
def TestLibraryWithFlatcHasEveryListedFile(tmp_path):
    SchemaFile = WriteSchema(tmp_path, "namespace a; entity A { name: String; }")
    OutputDirectory = tmp_path / "output"

    generator.Generate([SchemaFile], "a", OutputDirectory, FlatcFile)

    CppDirectory = OutputDirectory / "cpp"
    for FileName in ReadCMakeFiles(CppDirectory / "CMakeLists.txt"):
        assert (CppDirectory / FileName).is_file(), FileName


def TestOneLibraryHasEverySchema(tmp_path):
    First = WriteSchema(tmp_path, "namespace a; entity A { name: String; }", "first.pds")
    Second = WriteSchema(tmp_path, "namespace b; entity B { name: String; }", "second.pds")

    generator.Generate([First, Second], "both", tmp_path / "output", FlatcFile=None)

    CMakeFiles = ReadCMakeFiles(tmp_path / "output" / "cpp" / "CMakeLists.txt")
    assert {"a/first_pds.cpp", "b/second_pds.cpp"} <= CMakeFiles
    assert (tmp_path / "output" / "fbs" / "second.fbs").is_file()


def TestDocCommentsBecomeDescriptions():
    Schema = ReadModel("""
        namespace a;
        /// The thing.
        entity A
        {
            /// Its name.
            name: String;
        }
    """)

    assert Schema.Entities[0].Description == "The thing."
    assert Schema.Entities[0].Fields[0].Description == "Its name."


def TestMissingDocCommentsGiveDescriptionsFromTheNames():
    Schema = ReadModel("namespace a; entity A { display_name: String; }")

    assert Schema.Entities[0].Description == "The entity A."
    assert Schema.Entities[0].Fields[0].Description == "The display name."


InvalidSchemas = {
    "unsupported element type": (
        "namespace a; entity A { count: U32; }",
        "field 'count': the element type U32 is not supported yet"),
    "container": (
        "namespace a; entity A { names: Vector<String>; }",
        "field 'names': the type Vector<String> is not supported yet"),
    "built-in item type": (
        "namespace a; entity A { data: Varying; }",
        "field 'data': the type Varying is not supported yet"),
    "item": (
        "namespace a; item A { name: String; }",
        "items are not supported yet"),
    "include": (
        'include "other.pds"; namespace a; entity A { name: String; }',
        "include is not supported yet"),
    "entity before the namespace": (
        "entity A { name: String; }",
        "the file must set a namespace before its first entity"),
    "no entities": (
        "namespace a;",
        "the file has no entities"),
    "entity without fields": (
        "namespace a; entity A { }",
        "entity 'A' has no fields"),
    "two fields with one name": (
        "namespace a; entity A { name: String; name: String; }",
        "entity 'A' has more than one field named 'name'"),
    "two entities with one name": (
        "namespace a; entity A { name: String; } entity A { name: String; }",
        "more than one entity is named 'A'"),
    "entity named like a pds type": (
        "namespace a; entity Vector { name: String; }",
        "entity 'Vector': the name is reserved for a pds type"),
    "field name reserved in C++": (
        "namespace a; entity A { type_name: String; }",
        "entity 'A', field 'type_name': the name is reserved in the C++ code"),
    "syntax error": (
        "namespace a; entity A { name: String }",
        "line 1, column 38: syntax error"),
}


@pytest.mark.parametrize(
    "Text, Message",
    InvalidSchemas.values(),
    ids=InvalidSchemas.keys(),
)
def TestInvalidSchemaIsReportedAndWritesNothing(Text, Message, tmp_path):
    SchemaFile = WriteSchema(tmp_path, Text)
    OutputDirectory = tmp_path / "output"

    with pytest.raises(SchemaError) as Error:
        generator.Generate([SchemaFile], "test", OutputDirectory, FlatcFile=None)

    assert str(Error.value).startswith(f"{SchemaFile}: ")
    assert Message in str(Error.value)
    assert not OutputDirectory.exists()


def TestSchemaFilesWithOneNameAreRejected(tmp_path):
    First = WriteSchema(tmp_path / "one", "namespace a; entity A { name: String; }")
    Second = WriteSchema(tmp_path / "two", "namespace b; entity B { name: String; }")

    with pytest.raises(SchemaError, match="more than one schema file is named 'test.pds'"):
        generator.Generate([First, Second], "test", tmp_path / "output", FlatcFile=None)


def TestEntityInTwoSchemasIsRejected(tmp_path):
    First = WriteSchema(tmp_path, "namespace a; entity A { name: String; }", "first.pds")
    Second = WriteSchema(tmp_path, "namespace a; entity A { name: String; }", "second.pds")

    with pytest.raises(SchemaError, match="more than one schema has the entity 'a.A'"):
        generator.Generate([First, Second], "test", tmp_path / "output", FlatcFile=None)


def TestLibraryNameMustBeACMakeTargetName(tmp_path):
    SchemaFile = WriteSchema(tmp_path, "namespace a; entity A { name: String; }")

    with pytest.raises(GenerationError, match="the library name '1st library'"):
        generator.Generate([SchemaFile], "1st library", tmp_path / "output", FlatcFile=None)

    assert not (tmp_path / "output").exists()


def RunPdsc(*Arguments: str) -> subprocess.CompletedProcess:
    """Runs pdsc from the command line, as CMake does."""
    Environment = dict(os.environ)
    Environment["PYTHONPATH"] = str(SourceDirectory)
    Environment["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "pdsc", *Arguments],
        capture_output=True, text=True, env=Environment)


def TestCommandLineWritesTheLibrary(tmp_path):
    SchemaFile = WriteSchema(tmp_path, "namespace a; entity A { name: String; }")
    OutputDirectory = tmp_path / "output"

    Result = RunPdsc("--library", "a", "--output", str(OutputDirectory), str(SchemaFile))

    assert Result.returncode == 0, Result.stderr
    assert (OutputDirectory / "cpp" / "CMakeLists.txt").is_file()


def TestCommandLineReportsErrorsWithTheFileName(tmp_path):
    SchemaFile = WriteSchema(tmp_path, "namespace a; entity A { count: U32; }")

    Result = RunPdsc("--library", "a", "--output", str(tmp_path / "output"), str(SchemaFile))

    assert Result.returncode == 1
    assert Result.stderr.startswith(f"pdsc: error: {SchemaFile}: field 'count'")
