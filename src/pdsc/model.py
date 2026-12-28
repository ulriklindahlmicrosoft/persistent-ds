"""The language-neutral model of a .pds schema, read from its parse tree.

The generators of each output language read this model, not the parse tree. The model only holds
what pdsc supports so far; anything else in a schema is reported as not supported yet.
"""

import dataclasses
import pathlib

import lark

from pdsc.errors import SchemaError

# The names of the pds building blocks. Entities and items cannot use them as their names.
ElementTypeNames = {
    "Bool",
    "I8", "I16", "I32", "I64",
    "U8", "U16", "U32", "U64",
    "Float", "Double",
    "FVec2", "DVec2", "FVec3", "DVec3", "FVec4", "DVec4",
    "I8Vec2", "I16Vec2", "I32Vec2", "I64Vec2",
    "I8Vec3", "I16Vec3", "I32Vec3", "I64Vec3",
    "I8Vec4", "I16Vec4", "I32Vec4", "I64Vec4",
    "U8Vec2", "U16Vec2", "U32Vec2", "U64Vec2",
    "U8Vec3", "U16Vec3", "U32Vec3", "U64Vec3",
    "U8Vec4", "U16Vec4", "U32Vec4", "U64Vec4",
    "FMat2", "DMat2", "FMat3", "DMat3", "FMat4", "DMat4",
    "FQuat", "DQuat",
    "Uuid", "Hash", "EntityRef", "String", "ItemRef",
}
ContainerTypeNames = {"OptionalValue", "Vector", "OptionalVector", "IdxVector", "OptionalIdxVector"}
BuiltInItemTypeNames = {
    "ItemTable", "DirectedGraph", "BidirectionalMap", "IndexedVector",
    "Varying", "OpaqueBinaryBlob",
}
ReservedTypeNames = ElementTypeNames | ContainerTypeNames | BuiltInItemTypeNames

# The element types that pdsc supports so far
SupportedElementTypes = {"String"}


@dataclasses.dataclass(frozen=True)
class ValueType:
    """An element type in a container type, by their standard names."""

    Element: str                # for example "String" or "FVec3"
    Container: str = "None"     # "None" holds exactly one element

    def __str__(self) -> str:
        if self.Container == "None":
            return self.Element
        return f"{self.Container}<{self.Element}>"


@dataclasses.dataclass
class Field:
    """One field of an entity."""

    Name: str                   # snake_case, as written in the schema
    Description: str            # the doc comment, or a sentence made from the name
    Type: ValueType


@dataclasses.dataclass
class Entity:
    """One entity: the top-level item, stored as one file."""

    Name: str                   # PascalCase, as written in the schema
    Description: str
    Fields: list[Field]


@dataclasses.dataclass
class Schema:
    """One .pds file."""

    SourceFile: pathlib.Path    # the .pds file, as it was given to pdsc; errors name it
    FileName: str               # <schema>.pds
    Stem: str                   # <schema>: the file name without its extension
    Namespace: str              # the parts of the namespace, separated by dots
    Entities: list[Entity]

    @property
    def NamespaceParts(self) -> list[str]:
        """Returns the parts of the namespace, in order."""
        return self.Namespace.split(".")


def ReadDocumentation(DocComments: lark.Tree) -> str:
    """Joins the /// lines of a doc_comments node into one text."""
    Lines = [str(Token).removeprefix("///").strip() for Token in DocComments.children]
    return " ".join(Line for Line in Lines if Line)


def DescribeType(TypeNode: lark.Tree) -> str:
    """Returns the type of a field as it is written in the schema, for error messages."""
    Words = [str(Token) for Token in TypeNode.scan_values(lambda Value: True)]
    if TypeNode.data == "container_type":
        return f"{Words[0]}<{''.join(Words[1:])}>"
    if TypeNode.data == "item_reference":
        return ".".join(Words)

    # Built-in item types: the rule name in PascalCase is the standard name, for example ItemTable
    StandardName = "".join(Part.capitalize() for Part in TypeNode.data.split("_"))
    if Words:
        return f"{StandardName}<{', '.join(Words)}>"
    return StandardName


def ReadValueType(FieldName: str, TypeNode: lark.Tree) -> ValueType:
    """Reads the type of a field. Raises SchemaError for types that are not supported yet."""
    if TypeNode.data != "element_name":
        TypeText = DescribeType(TypeNode)
        raise SchemaError(f"field '{FieldName}': the type {TypeText} is not supported yet")

    Element = str(TypeNode.children[0])
    if Element not in SupportedElementTypes:
        Supported = ", ".join(sorted(SupportedElementTypes))
        raise SchemaError(
            f"field '{FieldName}': the element type {Element} is not supported yet, "
            f"only {Supported}")
    return ValueType(Element)


def ReadField(FieldNode: lark.Tree) -> Field:
    """Reads one field node of the parse tree."""
    DocComments, NameToken, TypeNode, *Extras = FieldNode.children
    Name = str(NameToken)

    if Extras:
        raise SchemaError(f"field '{Name}': default values and attributes are not supported yet")

    Description = ReadDocumentation(DocComments) or f"The {Name.replace('_', ' ')}."
    return Field(Name=Name, Description=Description, Type=ReadValueType(Name, TypeNode))


def ReadEntity(EntityNode: lark.Tree) -> Entity:
    """Reads one entity node of the parse tree, and checks its names."""
    DocComments, NameToken, Body = EntityNode.children
    Name = str(NameToken)

    if Name in ReservedTypeNames:
        raise SchemaError(f"entity '{Name}': the name is reserved for a pds type")

    Fields = [ReadField(FieldNode) for FieldNode in Body.children]
    if not Fields:
        raise SchemaError(f"entity '{Name}' has no fields")

    # Field names must be unique within the entity
    FieldNames = set()
    for EntityField in Fields:
        if EntityField.Name in FieldNames:
            raise SchemaError(f"entity '{Name}' has more than one field named '{EntityField.Name}'")
        FieldNames.add(EntityField.Name)

    Description = ReadDocumentation(DocComments) or f"The entity {Name}."
    return Entity(Name=Name, Description=Description, Fields=Fields)


def ReadSchema(Tree: lark.Tree, SourceFile: pathlib.Path) -> Schema:
    """Reads the model of a parsed .pds file.

    A file has one namespace for now, set before its first entity.
    """
    Namespace = ""
    Entities = []

    for Declaration in Tree.children:
        if Declaration.data == "include":
            raise SchemaError("include is not supported yet")
        if Declaration.data == "item":
            raise SchemaError("items are not supported yet, only entities")

        if Declaration.data == "namespace":
            if Namespace:
                raise SchemaError("more than one namespace in a file is not supported yet")
            Namespace = ".".join(str(Part) for Part in Declaration.children)
            continue

        # The only declaration left is an entity
        if not Namespace:
            raise SchemaError("the file must set a namespace before its first entity")
        Entities.append(ReadEntity(Declaration))

    if not Entities:
        raise SchemaError("the file has no entities")

    # Entity names must be unique within the file
    EntityNames = set()
    for SchemaEntity in Entities:
        if SchemaEntity.Name in EntityNames:
            raise SchemaError(f"more than one entity is named '{SchemaEntity.Name}'")
        EntityNames.add(SchemaEntity.Name)

    return Schema(
        SourceFile=SourceFile,
        FileName=SourceFile.name,
        Stem=SourceFile.stem,
        Namespace=Namespace,
        Entities=Entities,
    )
