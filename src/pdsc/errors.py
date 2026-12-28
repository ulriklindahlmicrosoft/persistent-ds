"""The errors that pdsc reports."""


class SchemaError(Exception):
    """A problem in a .pds schema. The message says what is wrong, and where when it is known."""


class GenerationError(Exception):
    """A problem while writing the output of a valid schema, for example when flatc fails."""
