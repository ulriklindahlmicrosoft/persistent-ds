"""Runs the steps of pdsc for the schemas of one library: parse, read the models, write each
output language, and run flatc.

Every output language is a self-contained folder of the output directory: fbs/, cpp/, and later
python/, csharp/ and rust/.
"""

import dataclasses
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
from pdsc.outputs import LibraryOptions
from pdsc.outputs import RenderedFile
from pdsc.outputs import WriteIfChanged

TemplateDirectory = pathlib.Path(__file__).resolve().parent / "templates"

# The output languages by the name of their folder, each with its function MakeFiles()
Languages = {
    "fbs": fbs,
    "cpp": cpp,
}

# The list of the files that pdsc wrote, kept in each language folder. pdsc removes the files on
# the list that it no longer writes, and never touches other files, such as a build folder.
WrittenFilesListName = ".pdsc_files"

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


def RunFlatc(
    FlatcFile: pathlib.Path,
    FbsFile: pathlib.Path,
    CppDirectory: pathlib.Path,
) -> list[pathlib.Path]:
    """Runs flatc on a .fbs file, writes the C++ code that changed to a folder, and returns the
    files that flatc wrote.

    flatc writes to a temporary folder first, so files that did not change keep their time.
    """
    with tempfile.TemporaryDirectory() as TemporaryDirectory:
        Command = [str(FlatcFile), *FlatcCppOptions, "-o", TemporaryDirectory, str(FbsFile)]
        Result = subprocess.run(Command, capture_output=True, text=True)
        if Result.returncode != 0:
            Output = (Result.stdout + Result.stderr).rstrip()
            raise GenerationError(f"flatc failed on {FbsFile}:\n{Output}")

        Files = []
        for Written in sorted(pathlib.Path(TemporaryDirectory).iterdir()):
            WriteIfChanged(CppDirectory / Written.name, Written.read_bytes())
            Files.append(CppDirectory / Written.name)
        return Files


def WriteFlatcCode(
    Schemas: list[model.Schema],
    FbsFiles: list[RenderedFile | CopiedFile],
    OutputDirectory: pathlib.Path,
    FlatcFile: pathlib.Path,
) -> list[pathlib.Path]:
    """Writes the C++ code that flatc generates from the .fbs files, and returns the files.

    The .fbs files are written to a temporary folder for flatc, so the C++ code does not depend
    on the fbs/ folder of the output.
    """
    with tempfile.TemporaryDirectory() as TemporaryDirectory:
        FbsDirectory = pathlib.Path(TemporaryDirectory)
        Moved = [
            dataclasses.replace(File, Path=FbsDirectory / File.Path.relative_to(OutputDirectory))
            for File in FbsFiles
        ]
        WriteFiles(Moved)

        Files = []
        for FbsFile, CppDirectory in cpp.GetFlatcRuns(Schemas, OutputDirectory):
            FbsCopy = FbsDirectory / FbsFile.relative_to(OutputDirectory)
            Files += RunFlatc(FlatcFile, FbsCopy, CppDirectory)
        return Files


def RemoveOldFiles(LanguageDirectory: pathlib.Path, WrittenFiles: list[pathlib.Path]) -> None:
    """Removes the files that pdsc wrote last time to a language folder, but not this time, and
    keeps the list of the files written this time.

    Folders that are empty after this are removed too.
    """
    ListFile = LanguageDirectory / WrittenFilesListName
    Written = sorted({File.relative_to(LanguageDirectory).as_posix() for File in WrittenFiles})

    WrittenBefore = []
    if ListFile.is_file():
        WrittenBefore = ListFile.read_text(encoding="utf-8").splitlines()

    for Name in WrittenBefore:
        if Name in Written:
            continue
        OldFile = LanguageDirectory / Name
        OldFile.unlink(missing_ok=True)

        # Remove the folders that are now empty, up to the language folder
        Folder = OldFile.parent
        while Folder != LanguageDirectory and Folder.is_dir() and not any(Folder.iterdir()):
            Folder.rmdir()
            Folder = Folder.parent

    WriteIfChanged(ListFile, "".join(f"{Name}\n" for Name in Written).encode("utf-8"))


def Generate(
    SchemaFiles: list[pathlib.Path],
    LibraryName: str,
    OutputDirectory: pathlib.Path,
    FlatcFile: pathlib.Path | None,
    LanguageNames: list[str] | None = None,
    WithTests: bool = False,
) -> None:
    """Writes the library of one or more .pds files, with one folder per output language.

    LanguageNames chooses the languages to write, by the names in Languages; all when it is None.
    WithTests also writes GoogleTest tests of the C++ library.
    Every check runs for every language before the first file is written, so schemas with an
    error write nothing. flatc is only run when FlatcFile is given; without it, the C++ project is
    not complete.
    """
    if LanguageNames is None:
        LanguageNames = list(Languages)
    for Name in LanguageNames:
        if Name not in Languages:
            raise GenerationError(f"there is no output language '{Name}'")

    Schemas = ReadSchemaFiles(SchemaFiles)
    Library = LibraryOptions(Name=LibraryName, WithTests=WithTests)

    # Make the files of every language, which checks the schemas for each of them
    FilesOfLanguage = {
        Name: Language.MakeFiles(Schemas, Library, OutputDirectory)
        for Name, Language in Languages.items()
    }

    for Name in LanguageNames:
        WriteFiles(FilesOfLanguage[Name])
        WrittenFiles = [File.Path for File in FilesOfLanguage[Name]]

        if Name == "cpp" and FlatcFile is not None:
            FbsFiles = FilesOfLanguage["fbs"]
            WrittenFiles += WriteFlatcCode(Schemas, FbsFiles, OutputDirectory, FlatcFile)

        RemoveOldFiles(OutputDirectory / Name, WrittenFiles)
