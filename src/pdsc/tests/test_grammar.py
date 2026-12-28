"""Tests of the pds schema grammar in pds.lark."""

import pathlib
import re

import lark
import pytest

from pdsc import parser

PdscDirectory = pathlib.Path(__file__).resolve().parent.parent
RepositoryDirectory = PdscDirectory.parent.parent
DocsDirectory = RepositoryDirectory / "docs"
ExamplesDirectory = RepositoryDirectory / "examples"

# A fenced code block marked as pds, possibly indented, for example inside a list
PdsBlockPattern = re.compile(r"^( *)```pds\n(.*?)^\1```", re.DOTALL | re.MULTILINE)


def FindDocumentationExamples():
    """Returns every pds code block in the documentation, as (name, text) pairs."""
    Examples = []
    for Path in sorted(DocsDirectory.rglob("*.md")):
        Text = Path.read_text(encoding="utf-8")
        for Number, Match in enumerate(PdsBlockPattern.finditer(Text), start=1):
            Indent = len(Match.group(1))
            Lines = Match.group(2).splitlines()
            Block = "\n".join(Line[Indent:] for Line in Lines)
            Name = f"{Path.relative_to(DocsDirectory)} example {Number}"
            Examples.append((Name, Block))
    return Examples


@pytest.fixture(scope="module")
def Parser():
    return parser.LoadParser()


DocumentationExamples = FindDocumentationExamples()


def TestDocumentationHasExamples():
    # Guards the test below, which would pass without checking anything if no block was found
    assert DocumentationExamples


@pytest.mark.parametrize(
    "Text",
    [Text for Name, Text in DocumentationExamples],
    ids=[Name for Name, Text in DocumentationExamples],
)
def TestDocumentationExampleParses(Parser, Text):
    Parser.parse(Text)


ExampleSchemas = sorted(ExamplesDirectory.rglob("*.pds"))


def TestExamplesHaveSchemas():
    # Guards the test below, which would pass without checking anything if no schema was found
    assert ExampleSchemas


@pytest.mark.parametrize(
    "SchemaFile",
    ExampleSchemas,
    ids=[str(Path.relative_to(ExamplesDirectory)) for Path in ExampleSchemas],
)
def TestExampleSchemaParses(Parser, SchemaFile):
    Parser.parse(SchemaFile.read_text(encoding="utf-8"))


ValidSchemas = {
    "empty file": "",
    "include only": 'include "other.pds";',
    "nested built-in item types": """
        namespace test;
        item A { t: ItemTable<ItemRef, ItemTable<String, Varying>> (in: nodes); }
    """,
    "graph flags": """
        namespace test;
        item A { g: DirectedGraph<ItemRef> (acyclic, single_root); }
    """,
    "doc comments and defaults": """
        namespace test;
        /// An item.
        item A
        {
            /// A field.
            scale: Float = -1.5e3;   // a plain comment
            is_visible: Bool = true;
        }
    """,
    "entity reference with a namespace": """
        namespace test;
        entity A { m: Vector<EntityRef<other.sub.Thing>>; }
    """,
    "keywords as field names": """
        namespace test;
        item A { size: U32; in: U32; item: U32; entity: U32; v: Vector<U32> (size: size); }
    """,
    "item name that starts like a container": """
        namespace test;
        item Vectors { a: U32; }
        item B { v: Vectors; i: IndexedVector<Vectors>; }
    """,
}


@pytest.mark.parametrize("Text", ValidSchemas.values(), ids=ValidSchemas.keys())
def TestValidSchemaParses(Parser, Text):
    Parser.parse(Text)


InvalidSchemas = {
    "type name with _": "namespace test; item Tex_Set { a: U32; }",
    "value type as ItemTable value":
        "namespace test; item A { t: ItemTable<String, Vector<U32>>; }",
    "upper case field name": "namespace test; item A { Count: U32; }",
    "unknown attribute": "namespace test; item A { a: U32 (color); }",
    "container of items": "namespace test; item B { x: U32; } item A { a: Vector<B>; }",
    "unknown element type": "namespace test; item A { a: Vector<FVec5>; }",
    "doc comment before namespace": "/// A namespace.\nnamespace test;",
    "missing semicolon": "namespace test; item A { a: U32 }",
}


@pytest.mark.parametrize("Text", InvalidSchemas.values(), ids=InvalidSchemas.keys())
def TestInvalidSchemaIsRejected(Parser, Text):
    with pytest.raises(lark.exceptions.UnexpectedInput):
        Parser.parse(Text)


def TestFieldTreeHasTheNamesPdscReads(Parser):
    # pdsc reads fields by these rule names, so renaming a rule in the grammar must fail here
    Tree = Parser.parse("namespace test; item A { positions: IdxVector<FVec3> (size: count); }")
    Field = next(Tree.find_data("field"))

    assert Field.children[1] == "positions"

    ContainerType = next(Field.find_data("container_type"))
    assert next(ContainerType.find_data("container")).children[0] == "IdxVector"
    assert next(ContainerType.find_data("element_name")).children[0] == "FVec3"

    SizeAttribute = next(Field.find_data("size_attribute"))
    assert SizeAttribute.children[0] == "count"
