"""Parses .pds schemas with the grammar in pds.lark."""

import functools
import pathlib

import lark

from pdsc.errors import SchemaError

GrammarFile = pathlib.Path(__file__).resolve().parent / "pds.lark"


@functools.cache
def LoadParser() -> lark.Lark:
    """Returns the parser for .pds schemas. It is created once."""
    return lark.Lark(GrammarFile.read_text(encoding="utf-8"), parser="lalr")


def ParseSchema(Text: str) -> lark.Tree:
    """Parses the text of a .pds schema, and returns its parse tree.

    Raises SchemaError with the line, the column and the text around a syntax error.
    """
    try:
        return LoadParser().parse(Text)
    except lark.exceptions.UnexpectedInput as Error:
        Position = f"line {Error.line}, column {Error.column}"
        Context = Error.get_context(Text).rstrip()
        raise SchemaError(f"{Position}: syntax error\n{Context}") from None
