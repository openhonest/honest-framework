"""schema_inspect: what a database holds right now, asked for rather than assumed.

Ported from declaro-persistum, adapted to honest-persist's bare-union Fault. It asks the engine the six
questions how_to_inspect hands it, all answered under the same names on every engine, and builds the live
schema out of the answers. A question the engine refuses comes back as a Fault, because a migration
worked out from a half-read schema drops whatever it could not see.
"""

import json
import re

from honest_persist.checks import _COMPARISON

from honest_persist._util import _pick, _read_or
from honest_persist.types import is_fault, refused
from honest_persist.view_registry import REGISTRY_NAME, REGISTRY_VIEWS, decode_registered_view

NOTHING = None
_NARROWS_BY_NOTHING = {"each": {}, "any_of": [], "none_of": []}
_IN_THE_DDL = "in_the_ddl"

_A_NAMED_RULE = re.compile(
    r'CONSTRAINT\s+["`\[]?(?P<name>\w+)["`\]]?\s+(?P<kind>CHECK|PRIMARY\s+KEY|UNIQUE)', re.IGNORECASE)
_WHAT_SQL_CALLS_IT = {"CHECK": "check", "PRIMARY KEY": "primary_key", "UNIQUE": "unique"}
_WHAT_POSTGRESQL_CALLS_IT = {"c": "check", "p": "primary_key", "u": "unique", "f": "check"}


_refused_inspect = lambda asked, said: refused(
    "inspection_refused", f"a database could not be asked what {asked} it holds: {said['message']}", {})


# inherits: hd=python/honest-persist/honest-persist.hd::_ask -> feature=specs/features/honest-persist.feature::_ask binds the table name when reading a catalogue question -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: _ask
async def _ask(query_run_statement, connection, engine, question, about):
    asked = {"text": question["text"], "parameters": dict.fromkeys(question["parameters"], about)}
    return await query_run_statement(connection, engine, asked)


_plainly = lambda spelled: spelled.split("(")[0].strip().lower()


_no_word_for_it = lambda spelled, table, _types: refused(
    "no_word_for_type", f"the column in {table!r} is a {spelled!r}, and this package has no word for it", {})


_the_word = lambda spelled, _table, types: types[_plainly(spelled)]


_TYPE_KNOWN = {True: _the_word, False: _no_word_for_it}


_COLUMN_READ = {
    True: lambda _row, held: held,
    False: lambda row, held: {"name": str(row["name"]), "declared_type": held,
                              "renamed_from": None, "references": None},
}


_an_index = lambda row: {"name": str(row["name"]), "columns": [], "unique": bool(row["is_unique"])}


_a_rule = lambda name, kind, columns: {
    "name": name, "kind": kind, "columns": columns, "rule": _NARROWS_BY_NOTHING, "value": None}


_the_rules_the_columns_carry = lambda columns: [
    _a_rule(f"{under}_{row['name']}", under, [str(row["name"])])
    for row in columns
    for under, held in filter(lambda uh: bool(row[uh[1]]),
                              (("not_null", "must_hold_something"), ("primary_key", "is_key")))
]


_the_rules_in_the_ddl = lambda spelled_out: [
    _a_rule(found.group("name"), _WHAT_SQL_CALLS_IT[" ".join(found.group("kind").upper().split())], [])
    for found in _A_NAMED_RULE.finditer(spelled_out)
]


# inherits: hd=python/honest-persist/honest-persist.hd::_the_rules_a_catalogue_carries -> feature=specs/features/honest-persist.feature::_the_rules_a_catalogue_carries reads the kind and name of a catalogue constraint -> test=python/honest-persist/conformance/laws_hp.py::_probe_inspect_edges
# hd: _the_rules_a_catalogue_carries
def _the_rules_a_catalogue_carries(row):
    said = str(row["kind"])
    return [_a_rule(str(row["name"]), _read_or(_WHAT_POSTGRESQL_CALLS_IT, said, lambda: ""), []) for _ in range(int(said in _WHAT_POSTGRESQL_CALLS_IT))]


_WHERE_THE_RULES_ARE = {
    True: lambda row: _the_rules_in_the_ddl(str(row["spelled_out"] or "")),
    False: _the_rules_a_catalogue_carries,
}


_the_rules_in = lambda constraints, columns: [
    *_the_rules_the_columns_carry(columns),
    *[rule for row in constraints for rule in _WHERE_THE_RULES_ARE[str(row["kind"]) == _IN_THE_DDL](row)],
]


_NAMED_CHECK = re.compile(
    r'CONSTRAINT\s+"(?P<name>(?:[^"]|"")*)"\s+CHECK\s*\(', re.IGNORECASE,
)
_DELETE = {"NO ACTION": "refuse", "RESTRICT": "refuse", "CASCADE": "cascade", "SET NULL": "set_null"}


# inherits: hd=python/honest-persist/honest-persist.hd::_sqlite_default -> feature=python/honest-persist/features/honest-persist.feature::_sqlite_default reads the declared SQLite default into a schema value -> test=python/honest-persist/conformance/probe_sqlite_migration.py::probe_sqlite_migration
# hd: _sqlite_default
def _sqlite_default(spelled, declared):
    kind = (
        spelled.startswith("'") and spelled.endswith("'"),
        spelled.upper() == "NULL",
        declared == "boolean" and spelled in {"0", "1"},
        bool(re.fullmatch(r"[+-]?[0-9]+", spelled)),
        bool(re.fullmatch(r"[+-]?(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", spelled)),
    )
    match kind:
        case (True, _, _, _, _):
            return spelled[1:-1].replace("''", "'")
        case (_, True, _, _, _):
            return None
        case (_, _, True, _, _):
            return spelled == "1"
        case (_, _, _, True, _):
            return int(spelled)
        case (_, _, _, _, True):
            return float(spelled)
        case _:
            return f"({spelled})"


# inherits: hd=python/honest-persist/honest-persist.hd::_sqlite_definition -> feature=python/honest-persist/features/honest-persist.feature::_sqlite_definition restores the relational SQLite definitions for planning -> test=python/honest-persist/conformance/probe_sqlite_migration.py::probe_sqlite_migration
# hd: _sqlite_definition
def _sqlite_definition(asked, name, read):
    columns = asked["columns"]
    indexes = asked["indexes"]
    constraints = []
    for row, column in zip(columns, read, strict=True):
        key = column["name"]
        match row:
            case {"parent": str() as parent, "on_delete": deletion, "parent_key": parent_key}:
                match _DELETE.get(deletion):
                    case None:
                        return refused("inspection_refused", f"Declare a supported deletion action for {name}.{key}.", {})
                    case action:
                        column["references"] = {"table": parent, "column": parent_key, "on_delete": action}
        match row["must_hold_something"]:
            case 1:
                constraints.append(_a_rule(f"not_null_{key}", "not_null", [key]))
        match row["starts_at"]:
            case str() as spelled:
                value = _sqlite_default(spelled, column["declared_type"])
                constraints.append({**_a_rule(f"default_{key}", "default", [key]), "value": value})
    primary = sorted(filter(lambda row: row["is_key"], columns), key=lambda row: row["is_key"])
    match primary:
        case [_, *_]:
            constraints.append(_a_rule("primary_key", "primary_key", [row["name"] for row in primary]))
    for row in asked["constraints"]:
        ddl = row["spelled_out"] or ""
        for found in _NAMED_CHECK.finditer(ddl):
            comparison = _COMPARISON.match(ddl, found.end())
            closes = _pick(comparison is not None, lambda: ddl[comparison.end():].lstrip().startswith(")"),
                            lambda: False)
            match (comparison, closes):
                case (re.Match(), True):
                    key = comparison["column"].removeprefix('"').removesuffix('"').replace('""', '"')
                    rule = _a_rule(found["name"].replace('""', '"'), "check", [key])
                    constraints.append({**rule, "value": comparison[0]})
                case _:
                    return refused("inspection_refused", f"Use a supported CHECK expression on {name}.", {})
    named_indexes = []
    for row in indexes:
        keys = json.loads(row["column_names"])
        match row["spelled_out"]:
            case "u":
                constraints.append(_a_rule(row["name"], "unique", keys))
            case "c":
                named_indexes.append({**_an_index(row), "columns": keys})
    return {"name": name, "columns": read, "indexes": named_indexes, "constraints": constraints}


# inherits: hd=python/honest-persist/honest-persist.hd::_a_table_out_of_the_answers -> feature=specs/features/honest-persist.feature::_a_table_out_of_the_answers reconstructs columns and constraints from the catalogue answers -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: _a_table_out_of_the_answers
def _a_table_out_of_the_answers(_refused, asked, name, types):
    # inherits: hd=python/honest-persist/honest-persist.hd::_a_column -> feature=specs/features/honest-persist.feature::_a_column resolves the catalogue column type into its declared spelling -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
    # hd: _a_column
    def _a_column(row, table, types):
        spelled = str(row["declared_type"])
        held = _TYPE_KNOWN[_plainly(spelled) in types](spelled, table, types)
        return _COLUMN_READ[is_fault(held)](row, held)
    columns = asked["columns"]
    read = [_a_column(row, name, types) for row in columns]
    unreadable = list(filter(is_fault, read))
    match (unreadable, columns):
        case ([], [{"parent": _}, *_]):
            return _sqlite_definition(asked, name, read)
        case _:
            return _EVERY_COLUMN_READ[unreadable != []](asked, name, read, unreadable)


_EVERY_COLUMN_READ = {
    True: lambda _asked, _name, _read, unreadable: unreadable[0],
    False: lambda asked, name, read, _unreadable: {
        "name": name, "columns": read,
        "indexes": [_an_index(row) for row in asked["indexes"]],
        "constraints": _the_rules_in(asked["constraints"], asked["columns"]),
    },
}

_FIRST_REFUSAL_OR = {
    True: lambda refused_qs, _asked, _name, _types: refused_qs[0],
    False: _a_table_out_of_the_answers,
}


_a_view = lambda row: {"name": str(row["name"]), "declaration": NOTHING, "freshness": NOTHING,
                       "cadence": NOTHING, "attempts_allowed": NOTHING}


# inherits: hd=python/honest-persist/honest-persist.hd::schema_inspect -> feature=specs/features/honest-persist.feature::schema_inspect restores registered View definitions without listing the registry as a user table -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
# hd: schema_inspect
async def schema_inspect(connection, engine, inspecting):
    """Ask a database the six questions and build what it holds out of the answers (declaration
    schema_inspect). A database with nothing in it comes back as a schema with nothing in it; a question
    the engine refused comes back as a Fault."""
    from honest_persist.io import query_run_statement

    # inherits: hd=python/honest-persist/honest-persist.hd::_one_table -> feature=specs/features/honest-persist.feature::_one_table reads the columns indexes and constraints for exactly one table -> test=python/honest-persist/conformance/probe_view_registry.py::probe_view_registry
    # hd: _one_table
    async def _one_table(query_run_statement, connection, engine, inspecting, name):
        asked = {
            about: await _ask(query_run_statement, connection, engine, inspecting[about], name)
            for about in ("columns", "indexes", "constraints")
        }
        refused_qs = [_refused_inspect(about, answer) for about, answer in filter(lambda aa: is_fault(aa[1]), asked.items())]
        return _FIRST_REFUSAL_OR[refused_qs != []](refused_qs, asked, name, inspecting["types"])

    tables = await _ask(query_run_statement, connection, engine, inspecting["tables"], "")
    views = await _ask(query_run_statement, connection, engine, inspecting["views"], "")
    refused_qs = [
        _refused_inspect(about, answer)
        for about, answer in filter(lambda aa: is_fault(aa[1]), (("tables", tables), ("views", views)))
    ]
    names = _TABLES_OR_NONE[is_fault(tables)](tables)
    registered = []
    if any(row["name"] == REGISTRY_NAME for row in names):
        rows = await _ask(query_run_statement, connection, engine, REGISTRY_VIEWS, "")
        if is_fault(rows):
            return _refused_inspect("view registry", rows)
        registered = [decode_registered_view(row["name"], row["definition"]) for row in rows]
    held = [
        await _one_table(query_run_statement, connection, engine, inspecting, str(row["name"]))
        for row in names if row["name"] != REGISTRY_NAME
    ]
    every_refusal = [*refused_qs, *filter(is_fault, registered), *filter(is_fault, held)]
    if every_refusal:
        return every_refusal[0]
    registered_names = {view["name"] for view in registered}
    return {"tables": held, "views": [*registered, *map(_a_view, (
        row for row in views if row["name"] not in registered_names
    ))]}


_TABLES_OR_NONE = {True: lambda _tables: [], False: lambda tables: tables}
