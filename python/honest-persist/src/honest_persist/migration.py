"""Schema validation, enum expansion and migration planning over declared schema data."""

from honest_persist._util import _pick, _read_or
from honest_persist.checks import _COMPARISON, compile_check
from honest_persist.schema import difference, order_operations, _must_run_before
from honest_persist.types import is_fault, refused


_check_column = lambda match: match["column"].removeprefix('"').removesuffix('"').replace('""', '"')

_constraint = lambda name, kind, columns, value: {
    "name": name, "kind": kind, "columns": columns, "rule": None, "value": value,
}
_DELETE_RULES = {"cascade": "cascade", "set null": "set_null", "no action": "refuse", "restrict": "refuse"}


# inherits: hd=python/honest-persist/honest-persist-migration.hd::_schema_records -> feature=python/honest-persist/features/honest-persist.feature::_schema_records reads a tables-only map as a Schema -> test=python/honest-persist/conformance/probe_sqlite_migration.py::probe_sqlite_migration
# hd: _schema_records
def _schema_records(schema):
    """Read either a spec table map or the package's ordered Schema record."""
    match schema:
        case {"tables": list()}:
            return schema
        case {"tables": {"columns": _}}:
            tables, views = schema, {}
        case {"tables": dict() as tables}:
            views = schema.get("views") or {}
        case _:
            tables, views = schema, {}
    records = []
    for name, table in tables.items():
        columns = []
        constraints = []
        for key, declared in table["columns"].items():
            reference = declared.get("references")
            match reference:
                case str():
                    parent, _, parent_key = reference.rpartition(".")
                    action = declared.get("on_delete") or "no action"
                    reference = {"table": parent, "column": parent_key,
                                 "on_delete": _read_or(_DELETE_RULES, action, lambda: action)}
            columns.append({"name": key, "declared_type": declared["type"], "references": reference,
                            "renamed_from": declared.get("renamed_from"), "literal_values": declared.get("literal_values")})
            flags = {
                "not_null": declared.get("nullable") is False,
                "primary_key": declared.get("primary_key"),
                "unique": declared.get("unique"),
                "check": "check" in declared,
                "default": "default" in declared,
            }
            constraints.extend(_constraint(f"{kind}_{key}", kind, [key], _pick(kind in {"check", "default"}, lambda: declared.get(kind), lambda: None))
                               for kind in filter(flags.get, flags))
        match table.get("primary_key"):
            case [_, *_] as keys:
                constraints.append(_constraint(f"primary_key_{name}", "primary_key", keys, None))
        for key, rule in (table.get("constraints") or {}).items():
            expression = rule.get("expression")
            named = rule.get("columns") or []
            match (rule["type"], named, expression):
                case ("check", [], str()):
                    comparison = _COMPARISON.fullmatch(expression.strip())
                    named = _pick(comparison is not None, lambda: [_check_column(comparison)], list)
            constraints.append(_constraint(key, rule["type"], named, expression))
        indexes = [{"name": key, "columns": index["columns"], "unique": bool(index.get("unique"))}
                   for key, index in (table.get("indexes") or {}).items()]
        records.append({"name": name, "columns": columns, "constraints": constraints, "indexes": indexes})
    return {"tables": records, "views": [{**view, "name": name} for name, view in views.items()]}


# inherits: hd=python/honest-persist/honest-persist-migration.hd::validate_schema -> feature=python/honest-persist/features/honest-persist.feature::validate_schema lists missing foreign key constraint index and view references -> test=python/honest-persist/conformance/probe_sqlite_migration.py::probe_sqlite_migration
# hd: validate_schema
def validate_schema(schema):
    """Return every unresolved table or column reference in a single Fault."""
    schema = _schema_records(schema)
    tables = {table["name"]: {column["name"] for column in table["columns"]}
              for table in schema["tables"]}
    sources = tables.keys() | {view["name"] for view in schema["views"]}
    broken = []
    invalid_checks = []
    for table in schema["tables"]:
        name = table["name"]
        for column in table["columns"]:
            match column["references"]:
                case {"table": referent, "column": key}:
                    referenced = tables.get(referent)
                    match referenced is None or key not in referenced:
                        case True:
                            broken.append({"owner": f"{name}.{column['name']}", "reference": f"{referent}.{key}"})
        for rule in table["indexes"] + table["constraints"]:
            named = set(rule["columns"])
            match rule.get("kind"):
                case "check":
                    expression = rule.get("value")
                    compiled = compile_check(expression)
                    match is_fault(compiled):
                        case True:
                            invalid_checks.append(f"{name}.{rule['name']}")
                        case False:
                            named.add(_check_column(_COMPARISON.fullmatch(expression.strip())))
            missing = named - tables[name]
            broken.extend({"owner": f"{name}.{rule['name']}", "reference": f"{name}.{column}"}
                          for column in sorted(missing))
    for view in schema["views"]:
        match view["declaration"]:
            case {"model": model, "across": across}:
                reads = [model, *(join["model"] for join in across or [])]
                broken.extend({"owner": view["name"], "reference": source}
                              for source in filter(lambda source: source not in sources, reads))
    match (broken, invalid_checks):
        case ([], []):
            return None
        case _:
            references = ", ".join(f"{entry['owner']} points to {entry['reference']}" for entry in broken)
            checks = ", ".join(invalid_checks)
            message = _pick(broken, lambda: f"Declare the missing references or correct their names. {references}", str)
            guidance = _pick(checks, lambda: f" Write supported CHECK expressions for {checks}.", str)
            return refused("schema_invalid", (message + guidance).strip(),
                           {"references": broken, "checks": invalid_checks})


_enum_name = lambda table, column: f"_hp_enum_{table['name']}_{column['name']}"
_enums = lambda schema: [
    (_enum_name(table, column), column["literal_values"])
    for table in schema["tables"] for column in filter(lambda c: c.get("literal_values") is not None, table["columns"])
]


# inherits: hd=python/honest-persist/honest-persist-migration.hd::expand_schema -> feature=python/honest-persist/features/honest-persist.feature::expand_schema realizes enum columns as foreign keys to text lookup tables -> test=python/honest-persist/conformance/probe_sqlite_migration.py::probe_sqlite_migration
# hd: expand_schema
def expand_schema(schema):
    """Replace each literal set with its text foreign key and lookup table."""
    supplied = schema
    schema = _schema_records(schema)
    enum_sets = _enums(schema)
    match enum_sets:
        case []:
            return supplied
    occupied = {table["name"] for table in schema["tables"]}
    lookup = []
    for name, members in enum_sets:
        match name in occupied:
            case True:
                return refused("schema_invalid", f"Give {name} a distinct lookup name.", {"table": name})
        for member in members:
            match member:
                case str():
                    pass
                case _:
                    return refused("schema_invalid", f"Declare only text members for {name}.", {"table": name})
        occupied.add(name)
        lookup.append({
            "name": name,
            "columns": [{"name": "value", "declared_type": "text", "renamed_from": None, "references": None}],
            "constraints": [
                {"name": "enum_key", "kind": "primary_key", "columns": ["value"], "rule": None, "value": None},
                {"name": "enum_not_null", "kind": "not_null", "columns": ["value"], "rule": None, "value": None},
            ],
            "indexes": [],
        })
    tables = []
    for table in schema["tables"]:
        columns = []
        for column in table["columns"]:
            match (column.get("literal_values"), column["references"]):
                case (None, _):
                    columns.append(column)
                    continue
                case (_, None):
                    name = _enum_name(table, column)
                case _:
                    qualified = f"{table['name']}.{column['name']}"
                    return refused("schema_invalid", f"Remove the separate foreign key from enum {qualified}.",
                                   {"column": qualified})
            relational_column = dict(column)
            del relational_column["literal_values"]
            columns.append({
                **relational_column,
                "declared_type": "text",
                "references": {"table": name, "column": "value", "on_delete": "refuse"},
            })
        tables.append({**table, "columns": columns})
    return {**schema, "tables": [*lookup, *tables]}


# inherits: hd=python/honest-persist/honest-persist-migration.hd::enum_seed_queries -> feature=python/honest-persist/features/honest-persist.feature::enum_seed_queries plans idempotent inserts of declared enum members -> test=python/honest-persist/conformance/probe_sqlite_migration.py::probe_sqlite_migration
# hd: enum_seed_queries
def enum_seed_queries(schema, dialect):
    """Produce a bound, idempotent insert for each lookup member."""
    from honest_persist.spelling import _quoted, _statement

    marker = {"sqlite": "?", "turso": "?", "postgresql": "$1"}.get(dialect)
    match marker:
        case None:
            return refused("no_such_engine", f"Choose a supported enum dialect instead of {dialect!r}.", {})
    return [
        _statement(f'INSERT INTO {_quoted(name)} ("value") VALUES ({marker}) ON CONFLICT ("value") DO NOTHING', [member])
        for name, members in _enums(_schema_records(schema)) for member in dict.fromkeys(members)
    ]


# inherits: hd=python/honest-persist/honest-persist-migration.hd::_enum_cleanup_queries -> feature=python/honest-persist/features/honest-persist.feature::_enum_cleanup_queries removes obsolete enum members when no row uses them -> test=python/honest-persist/conformance/probe_sqlite_migration.py::probe_sqlite_migration
# hd: _enum_cleanup_queries
def _enum_cleanup_queries(schema, dialect):
    from honest_persist.spelling import _quoted, _statement

    queries = []
    for table in _schema_records(schema)["tables"]:
        for column in filter(lambda column: column.get("literal_values") is not None, table["columns"]):
            lookup = _quoted(_enum_name(table, column))
            members = list(dict.fromkeys(column["literal_values"]))
            markers = ", ".join(_pick(dialect == "postgresql", lambda: f"${index}", lambda: "?")
                                for index in range(1, len(members) + 1))
            keep_members = _pick(markers, lambda: f'"value" NOT IN ({markers}) AND ', str)
            not_used = (f'NOT EXISTS (SELECT 1 FROM {_quoted(table["name"])} '
                        f'WHERE {_quoted(column["name"])} = {lookup}."value")')
            queries.append(_statement(f"DELETE FROM {lookup} WHERE {keep_members}{not_used}", members))
    return queries


# inherits: hd=python/honest-persist/honest-persist-migration.hd::diff -> feature=python/honest-persist/features/honest-persist.feature::diff orders dependencies and returns an empty plan after SQLite inspection -> test=python/honest-persist/conformance/probe_sqlite_migration.py::probe_sqlite_migration
# hd: diff
def diff(current, target, decisions=None):
    """Compute a serializable plan and keep dependency indices in operation-list order."""
    live = expand_schema(current)
    wanted = expand_schema(target)
    for schema in (live, wanted):
        match is_fault(schema):
            case True:
                return schema
        invalid = validate_schema(schema)
        match is_fault(invalid):
            case True:
                return invalid
    live, wanted = _schema_records(live), _schema_records(wanted)
    operations = difference(live, wanted)
    live_columns = {table["name"]: {column["name"]: column for column in table["columns"]}
                    for table in live["tables"]}
    wanted_columns = {table["name"]: {column["name"] for column in table["columns"]}
                      for table in wanted["tables"]}
    renamed = set()
    for operation in filter(lambda operation: operation["kind"] == "add_column", operations):
        column = operation["columns"][0]
        previous = column["renamed_from"]
        name = operation["table"]
        match previous in live_columns[name] and previous not in wanted_columns[name]:
            case True:
                renamed.add((name, previous))
                operation.update(kind="rename_column", column=previous, renamed_to=column["name"])
    operations = list(filter(lambda operation: operation["kind"] != "drop_column"
                             or (operation["table"], operation["column"]) not in renamed, operations))
    added_columns = [*filter(lambda operation: operation["kind"] == "add_column", operations)]
    ambiguities = []
    for dropped in filter(lambda operation: operation["kind"] == "drop_column", operations):
        table, column = dropped["table"], dropped["column"]
        key = f"{table}.{column}"
        dropped_type = live_columns[table][column]["declared_type"]
        match (decisions or {}).get(key):
            case "drop":
                continue
        for added in filter(lambda operation: operation["table"] == table
                            and operation["columns"][0]["declared_type"] == dropped_type, added_columns):
            ambiguities.append({"type": "possible_rename", "table": table,
                                "from_column": column, "to_column": added["column"],
                                "confidence": 0.7, "message": f"Declare a rename or confirm dropping {key}."})
    ordered = order_operations(operations)
    match is_fault(ordered):
        case True:
            return ordered
    positions = {id(operation): index for index, operation in enumerate(operations)}
    dependencies = _must_run_before(operations)
    return {"operations": operations, "dependencies": {index: sorted(before) for index, before in dependencies.items()},
            "execution_order": [positions[id(operation)] for operation in ordered], "ambiguities": ambiguities}


_RECONSTRUCTIONS = frozenset({"alter_column", "drop_column", "add_foreign_key", "drop_foreign_key", "drop_constraint"})


# inherits: hd=python/honest-persist/honest-persist-migration.hd::requires_reconstruction -> feature=python/honest-persist/features/honest-persist.feature::requires_reconstruction recognizes SQLite operations that rebuild a table -> test=python/honest-persist/conformance/probe_sqlite_migration.py::probe_sqlite_migration
# hd: requires_reconstruction
def requires_reconstruction(operation, dialect):
    """Decide which table changes need a replacement table."""
    return dialect in {"sqlite", "turso"} and operation["kind"] in _RECONSTRUCTIONS
