"""Apply validated migration plans through the engine transaction boundary."""

from honest_persist.migration import (
    _enum_cleanup_queries, _schema_records, enum_seed_queries, expand_schema,
    requires_reconstruction, validate_schema,
)
from honest_persist.types import is_fault, is_no_match, refused


# inherits: hd=python/honest-persist/honest-persist.hd::apply -> feature=python/honest-persist/features/honest-persist.feature::apply verifies foreign keys before committing a rebuilt SQLite table -> test=python/honest-persist/conformance/probe_sqlite_migration.py::probe_sqlite_migration
# hd: apply
async def apply(result, target, connection, dialect):
    """Apply an ordered migration on the connection supplied by the caller."""
    return await _apply_migration_plan(result, target, connection, dialect)


# inherits: hd=python/honest-persist/honest-persist.hd::_apply_migration_plan -> feature=python/honest-persist/features/honest-persist.feature::_apply_migration_plan rejects a failed migration before committing changes -> test=python/honest-persist/conformance/probe_sqlite_migration.py::probe_sqlite_migration
# hd: _apply_migration_plan
async def _apply_migration_plan(result, target, connection, dialect):
    """Validate and execute the ordered plan atomically, then seed declared enum members."""
    from honest_persist.engines import how_to_write
    from honest_persist.io import query_run_together
    from honest_persist.spelling import _rebuild, spell_operation

    match is_fault(result):
        case True:
            return result
    wanted = expand_schema(target)
    match is_fault(wanted):
        case True:
            return wanted
    invalid = validate_schema(wanted)
    match is_fault(invalid):
        case True:
            return invalid
    match result["ambiguities"]:
        case [_, *_] as ambiguities:
            return refused("ambiguous_migration", "Resolve the migration ambiguities before applying the plan.",
                           {"ambiguities": ambiguities})
    operations = [result["operations"][position] for position in result["execution_order"]]
    statements = []
    reconstructing = dialect == "sqlite" and any(requires_reconstruction(operation, dialect) for operation in operations)
    seeds = enum_seed_queries(target, dialect)
    match is_fault(seeds):
        case True:
            return seeds
    tables = {table["name"]: table for table in _schema_records(wanted)["tables"]}
    for operation in operations:
        match (dialect, requires_reconstruction(operation, dialect)):
            case ("sqlite", True):
                name = operation["table"]
                match tables.get(name):
                    case None:
                        return refused("schema_invalid", f"Declare the replacement definition for {name}.", {"table": name})
                    case table:
                        replacement = {**operation, "temporary_name": f"_hp_tmp_{name}_migration",
                                       "columns": table["columns"], "constraints": table["constraints"],
                                       "indexes": table["indexes"]}
                        group = _rebuild(replacement, dialect)
            case _:
                group = spell_operation(operation, dialect, False)
        match is_fault(group) or is_no_match(group):
            case True:
                return group
        statements.extend(group)
    statements.extend(seeds)
    statements.extend(_enum_cleanup_queries(target, dialect))
    match statements:
        case [_, *_]:
            ran = await query_run_together(connection, dialect, statements,
                                           {**how_to_write(dialect), "reconstructing": reconstructing})
            match is_fault(ran):
                case True:
                    return ran
    return {"success": True, "executed_sql": [statement["text"] for statement in statements],
            "operations_applied": len(operations), "error": None, "error_operation": None}
