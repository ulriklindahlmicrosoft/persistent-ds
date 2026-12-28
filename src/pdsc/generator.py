"""Runs the steps of pdsc for the schemas of one library: parse, read the models, write each
output language, and run flatc.

Every output language is a self-contained folder of the output directory: fbs/, cpp/, and later
python/, csharp/ and rust/.
"""

import pathlib
import subprocess
import tempfile

import jinja2

from pdsc import cpp
from pdsc import fbs
from pdsc import model
from pdsc import parser
from pdsc.errors import GenerationError
from pdsc.errors import SchemaError
from pdsc.outputs import CopiedFile
from pdsc.outputs import RenderedFile
from pdsc.outputs import WriteIfChanged

TemplateDirectory = pathlib.Path(__file__).resolve().parent / "templates"

# The output languages, each with its function MakeFiles()
Languages = [fbs, cpp]

# The options of flatc for C++
FlatcCppOptions = ["--cpp", "--cpp-std", "c++17", "--scoped-enums", "--gen-compare"]


def ReadSchemaFile(SchemaFile: pathlib.Path) -> model.Schema:
    """Parses a .pds file, and returns its model."""
    Text = SchemaFile.read_text(encoding="utf-8")
    Tree = parser.ParseSchema(Text)
    return model.ReadSchema(Tree, SchemaFile)


def ReadSchemaFiles(SchemaFiles: list[pathlib.Path]) -> list[model.Schema]:
    """Reads the schemas of one library, and checks that they fit together."""
    Schemas = []
    for SchemaFile in SchemaFiles:
        try:
            Schemas.append(ReadSchemaFile(SchemaFile))
        except SchemaError as Error:
            raise SchemaError(f"{SchemaFile}: {Error}") from None

    # The output files are named after the schema files
    Stems = [Schema.Stem for Schema in Schemas]
    for Stem in Stems:
        if Stems.count(Stem) > 1:
            raise SchemaError(f"more than one schema file is named '{Stem}.pds'")

    # Every entity must have its own fully qualified name
    FullNames = [
        f"{Schema.Namespace}.{Entity.Name}" for Schema in Schemas for Entity in Schema.Entities
    ]
    for FullName in FullNames:
        if FullNames.count(FullName) > 1:
            raise SchemaError(f"more than one schema has the entity '{FullName}'")

    return Schemas


def WriteFiles(Files: list[RenderedFile | CopiedFile]) -> None:
    """Writes rendered and copied files. The line endings of rendered files are always \\n."""
    Environment = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TemplateDirectory),
        undefined=jinja2.StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    for File in Files:
        if isinstance(File, CopiedFile):
            WriteIfChanged(File.Path, File.Source.read_bytes())
        else:
            Contents = Environment.get_template(File.Template).render(File.Context)
            WriteIfChanged(File.Path, Contents.encode("utf-8"))


def RunFlatc(FlatcFile: pathlib.Path, FbsFile: pathlib.Path, CppDirectory: pathlib.Path) -> None:
    """Runs flatc on a .fbs file, and writes the C++ code that changed to a folder.

    flatc writes to a temporary folder first, so files that did not change keep their time.
    """
    with tempfile.TemporaryDirectory() as TemporaryDirectory:
        Command = [str(FlatcFile), *FlatcCppOptions, "-o", TemporaryDirectory, str(FbsFile)]
        Result = subprocess.run(Command, capture_output=True, text=True)
        if Result.returncode != 0:
            Output = (Result.stdout + Result.stderr).rstrip()
            raise GenerationError(f"flatc failed on {FbsFile}:\n{Output}")

        for Written in sorted(pathlib.Path(TemporaryDirectory).iterdir()):
            WriteIfChanged(CppDirectory / Written.name, Written.read_bytes())


def Generate(
    SchemaFiles: list[pathlib.Path],
    LibraryName: str,
    OutputDirectory: pathlib.Path,
    FlatcFile: pathlib.Path | None,
) -> None:
    """Writes the library of one or more .pds files, with one folder per output language.

    Every check runs before the first file is written, so schemas with an error write nothing.
    flatc is only run when FlatcFile is given; without it, the C++ library is not complete.
    """
    Schemas = ReadSchemaFiles(SchemaFiles)

    # Make every file first, which checks the schemas for each language
    Files: list[RenderedFile | CopiedFile] = []
    for Language in Languages:
        Files += Language.MakeFiles(Schemas, LibraryName, OutputDirectory)

    WriteFiles(Files)

    if FlatcFile is not None:
        for FbsFile, CppDirectory in cpp.GetFlatcRuns(Schemas, OutputDirectory):
            RunFlatc(FlatcFile, FbsFile, CppDirectory)
