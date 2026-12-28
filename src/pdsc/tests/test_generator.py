"""Tests of the generator: the model, the files it writes, and its errors."""

import os
import pathlib
import subprocess
import sys

import pytest

from pdsc import generator
from pdsc import model
from pdsc import parser
from pdsc.errors import SchemaError

PdscDirectory = pathlib.Path(__file__).resolve().parent.parent
ExamplesDirectory = PdscDirectory.parent.parent / "examples"

ExampleSchemas = sorted(ExamplesDirectory.glob("*/*.pds"))


def WriteSchema(Directory: pathlib.Path, Text: str) -> pathlib.Path:
    """Writes the text of a schema to test.pds in a directory, and returns the file."""
    SchemaFile = Directory / "test.pds"
    SchemaFile.write_text(Text, encoding="utf-8")
    return SchemaFile


def ReadModel(Text: str) -> model.Schema:
    """Returns the model of the text of a schema."""
    return model.ReadSchema(parser.ParseSchema(Text), "test.pds")


@pytest.mark.parametrize(
    "SchemaFile",
    ExampleSchemas,
    ids=[SchemaFile.parent.name for SchemaFile in ExampleSchemas],
)
def TestExampleSchemaIsGenerated(SchemaFile, tmp_path):
    Written = generator.Generate(SchemaFile, tmp_path, FlatcFile=None)

    assert Written
    assert all(OutputFile.is_file() for OutputFile in Written)


def TestListedFilesAreTheFilesWritten(tmp_path):
    SchemaFile = WriteSchema(tmp_path, "namespace game.world; entity Scene { name: String; }")
    OutputDirectory = tmp_path / "output"

    Schema = generator.ReadSchemaFile(SchemaFile)
    Listed = generator.ListOutputFiles(Schema, OutputDirectory, RunsFlatc=False)
    Written = generator.Generate(SchemaFile, OutputDirectory, FlatcFile=None)

    FilesOnDisk = {Path for Path in OutputDirectory.rglob("*") if Path.is_file()}
    assert set(Listed) == set(Written) == FilesOnDisk


def TestCppFilesAreInTheNamespaceFolder(tmp_path):
    SchemaFile = WriteSchema(tmp_path, "namespace game.world; entity Scene { name: String; }")

    Written = generator.Generate(SchemaFile, tmp_path / "output", FlatcFile=None)

    Names = {OutputFile.relative_to(tmp_path / "output").as_posix() for OutputFile in Written}
    assert Names == {
        "fbs/test.fbs",
        "cpp/game/world/test_pds.h",
        "cpp/game/world/test_pds.cpp",
        "cpp/game/world/test_packing.h",
        "cpp/game/world/test_packing.cpp",
    }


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
        generator.Generate(SchemaFile, OutputDirectory, FlatcFile=None)

    assert Message in str(Error.value)
    assert not OutputDirectory.exists()


def RunPdsc(*Arguments: str) -> subprocess.CompletedProcess:
    """Runs pdsc from the command line, as CMake does."""
    Environment = dict(os.environ)
    Environment["PYTHONPATH"] = str(PdscDirectory.parent)
    Environment["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "pdsc", *Arguments],
        capture_output=True, text=True, env=Environment)


def TestCommandLineReportsErrorsWithTheFileName(tmp_path):
    SchemaFile = WriteSchema(tmp_path, "namespace a; entity A { count: U32; }")

    Result = RunPdsc("--output", str(tmp_path / "output"), str(SchemaFile))

    assert Result.returncode == 1
    assert Result.stderr.startswith(f"{SchemaFile}: error: field 'count'")


def TestCommandLineListsTheFilesWithoutWriting(tmp_path):
    SchemaFile = WriteSchema(tmp_path, "namespace a; entity A { name: String; }")
    OutputDirectory = tmp_path / "output"

    Result = RunPdsc("--list-outputs", "--output", str(OutputDirectory), str(SchemaFile))

    assert Result.returncode == 0
    assert f"{OutputDirectory.as_posix()}/fbs/test.fbs" in Result.stdout.splitlines()
    assert not OutputDirectory.exists()
