"""Runs the steps of pdsc for one .pds schema: parse, read the model, write each output, run flatc.

Every output language writes below its own folder of the output directory: fbs/, cpp/, and later
python/, csharp/ and rust/.
"""

import pathlib
import subprocess

import jinja2

from pdsc import cpp
from pdsc import fbs
from pdsc import model
from pdsc import parser
from pdsc.errors import GenerationError

TemplateDirectory = pathlib.Path(__file__).resolve().parent / "templates"

# The output languages, each with its functions GetOutputFiles() and MakeContext()
Languages = [fbs, cpp]

# The options of flatc for C++. The pds runtime compiles its own schemas with the same options.
FlatcCppOptions = ["--cpp", "--cpp-std", "c++17", "--scoped-enums", "--gen-compare"]


def ReadSchemaFile(SchemaFile: pathlib.Path) -> model.Schema:
    """Parses a .pds file, and returns its model."""
    Text = SchemaFile.read_text(encoding="utf-8")
    Tree = parser.ParseSchema(Text)
    return model.ReadSchema(Tree, SchemaFile.name)


def GetFlatcOutputFiles(Schema: model.Schema, OutputDirectory: pathlib.Path) -> list[pathlib.Path]:
    """Returns the files that flatc writes for a schema."""
    return [OutputDirectory / "cpp" / f"{Schema.Stem}_generated.h"]


def ListOutputFiles(
    Schema: model.Schema,
    OutputDirectory: pathlib.Path,
    RunsFlatc: bool,
) -> list[pathlib.Path]:
    """Returns every file that Generate() writes for a schema."""
    Files = []
    for Language in Languages:
        Files += Language.GetOutputFiles(Schema, OutputDirectory).values()
    if RunsFlatc:
        Files += GetFlatcOutputFiles(Schema, OutputDirectory)
    return Files


def RunFlatc(FlatcFile: pathlib.Path, Schema: model.Schema, OutputDirectory: pathlib.Path) -> None:
    """Runs flatc on the .fbs file of a schema, and writes its C++ code to cpp/."""
    FbsFile = fbs.GetOutputFiles(Schema, OutputDirectory)["fbs/schema.fbs.jinja"]
    Command = [str(FlatcFile), *FlatcCppOptions, "-o", str(OutputDirectory / "cpp"), str(FbsFile)]
    Result = subprocess.run(Command, capture_output=True, text=True)
    if Result.returncode != 0:
        Output = (Result.stdout + Result.stderr).rstrip()
        raise GenerationError(f"flatc failed on {FbsFile}:\n{Output}")


def Generate(
    SchemaFile: pathlib.Path,
    OutputDirectory: pathlib.Path,
    FlatcFile: pathlib.Path | None,
) -> list[pathlib.Path]:
    """Writes every output of a .pds file, and returns the files written.

    Every check runs before the first file is written, so a schema with an error writes nothing.
    flatc is only run when FlatcFile is given.
    """
    Schema = ReadSchemaFile(SchemaFile)

    # Make the context of every template first, which checks the schema for each language
    Renders = []
    for Language in Languages:
        Context = Language.MakeContext(Schema)
        for Template, OutputFile in Language.GetOutputFiles(Schema, OutputDirectory).items():
            Renders.append((Template, Context, OutputFile))

    # Write the files. The line endings are always \n, so the files are the same on every system.
    Environment = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TemplateDirectory),
        undefined=jinja2.StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    for Template, Context, OutputFile in Renders:
        OutputFile.parent.mkdir(parents=True, exist_ok=True)
        Contents = Environment.get_template(Template).render(Context)
        OutputFile.write_text(Contents, encoding="utf-8", newline="\n")

    if FlatcFile is not None:
        RunFlatc(FlatcFile, Schema, OutputDirectory)

    return ListOutputFiles(Schema, OutputDirectory, RunsFlatc=FlatcFile is not None)
