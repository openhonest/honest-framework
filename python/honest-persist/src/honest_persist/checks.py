"""Compile the supported CHECK comparisons into pure row predicates."""

import operator
import re

from honest_persist.types import refused

_IDENTIFIER = r'(?:"(?:[^"]|"")+"|[A-Za-z_][A-Za-z_0-9]*)'
_VALUE = r"(?:'(?:[^']|'')*'|[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)|NULL|TRUE|FALSE)"
_COMPARISON = re.compile(
    rf"(?P<column>{_IDENTIFIER})\s*(?P<op><=|>=|<>|!=|=|<|>|IS\s+NOT\b|IS\b)"
    rf"\s*(?P<value>{_VALUE})", re.IGNORECASE,
)
_OPERATORS = {
    "=": operator.eq, "!=": operator.ne, "<>": operator.ne,
    "<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
}


# inherits: hd=python/honest-persist/honest-persist-checks.hd::compile_check -> feature=python/honest-persist/features/honest-persist.feature::compile_check checks a comparison boundary and SQL NULL and refuses an invalid expression -> test=python/honest-persist/conformance/probe_sqlite_migration.py::probe_sqlite_migration
# hd: compile_check
def compile_check(expression):
    """Compile one comparison. A SQL UNKNOWN comparison passes a CHECK."""
    match expression:
        case str():
            found = _COMPARISON.fullmatch(expression.strip())
        case _:
            found = None
    match found:
        case None:
            return refused("check_unsupported", "Write CHECK as a column compared with a literal.",
                           {"expression": expression})
    token = found["value"]
    op = " ".join(found["op"].upper().split())
    column = found["column"].removeprefix('"').removesuffix('"').replace('""', '"')
    match (token.upper(), token.startswith("'"), "." in token):
        case ("NULL", _, _):
            value = None
        case ("TRUE", _, _):
            value = True
        case ("FALSE", _, _):
            value = False
        case (_, True, _):
            value = token[1:-1].replace("''", "'")
        case (_, False, True):
            value = float(token)
        case _:
            value = int(token)
    match (op, token.upper()):
        case ("IS", "NULL"):
            return lambda row: row[column] is None
        case ("IS NOT", "NULL"):
            return lambda row: row[column] is not None
        case ("IS" | "IS NOT", _):
            return refused("check_unsupported", "Use IS NULL or IS NOT NULL in a CHECK.", {"expression": expression})
        case _:
            match _OPERATORS.get(op):
                case None:
                    return refused("check_unsupported", f"Use a supported comparison instead of {op!r}.",
                                   {"expression": expression})
                case compare:
                    return lambda row: row[column] is None or value is None or compare(row[column], value)
