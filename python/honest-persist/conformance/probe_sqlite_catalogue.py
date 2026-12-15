"""Cross-check schema and CHECK semantics against a live SQLite catalogue."""

import asyncio
from contextlib import closing
import sqlite3
from unittest import TestCase

import honest_persist as hp


def _check_predicates(db):
    for expression, values in (
        ("x IS NULL", (None, 1)),
        ("x IS NOT NULL", (1, None)),
        ("x = TRUE", (1, 0)),
        ("x = FALSE", (0, 1)),
        ("x = 'O''Reilly'", ("O'Reilly", "other")),
        ("x <= 1.25", (1.25, 1.26)),
    ):
        predicate = hp.compile_check(expression)
        for value in values:
            expected, = db.execute(f"SELECT {expression} FROM (SELECT ? AS x)", (value,)).fetchone()
            assert predicate({"x": value}) is bool(expected), (expression, value)
    # IGNORECASE admits dotted I, but the normalized spelling is not an ASCII operator.
    for expression in ("x IS TRUE", "x \u0130S NULL"):
        refusal = hp.compile_check(expression)
        assert refusal["code"] == "check_unsupported" and refusal["detail"]["expression"] == expression


async def _catalogue(db):
    inspector = hp.how_to_inspect("sqlite")
    db.execute("""CREATE TABLE facts (
        a TEXT DEFAULT NULL, b BOOLEAN DEFAULT 1, c INTEGER DEFAULT -4,
        d REAL DEFAULT 0.75, e TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE (a,b))""")
    table, = (await hp.schema_inspect(db, "sqlite", inspector))["tables"]
    defaults = {r["columns"][0]: r["value"] for r in table["constraints"] if r["kind"] == "default"}
    assert defaults == {"a": None, "b": True, "c": -4, "d": 0.75, "e": "(CURRENT_TIMESTAMP)"}
    assert defaults["b"] is True
    assert [r["columns"] for r in table["constraints"] if r["kind"] == "unique"] == [["a", "b"]]
    for clause, reason in (
        ("REFERENCES facts(c) ON DELETE SET DEFAULT", "deletion action"),
        ('CONSTRAINT "complex" CHECK (x > 0 AND x < 10)', "CHECK expression"),
    ):
        db.execute(f"CREATE TABLE bad (x INTEGER {clause})")
        result = await hp.schema_inspect(db, "sqlite", inspector)
        assert result["code"] == "inspection_refused" and reason in result["message"], result
        db.execute("DROP TABLE bad")

    db.execute("BEGIN")
    db.execute("INSERT INTO facts DEFAULT VALUES")
    result = await hp.query_run_together(db, "sqlite", [{"text": "DELETE FROM facts", "parameters": {}}],
                                         hp.how_to_write("sqlite"))
    assert result["code"] == "group_refused" and db.in_transaction
    assert db.execute("SELECT b,c,d FROM facts").fetchall() == [(1, -4, 0.75)]
    db.rollback()


async def _missing_driver(db):
    crew = hp.crew_make()
    database = {"crew": crew, "engine": "absent", "writers": [db], "channel": None}
    hp.crew_deposit(crew, {"text": "INSERT INTO facts DEFAULT VALUES", "parameters": {}})
    try:
        with TestCase().assertLogs("honest_persist", level="ERROR") as logged:
            await hp.crew_start(database, hp.lifecycle_turn)
            result = await asyncio.wait_for(crew["drainers"][0], 2)
        assert hp.is_no_match(result) and "absent" in result["looked_for"]
        assert len(logged.records) == 1 and "drainer_driver_missing" in logged.output[0]
        assert db.execute("SELECT count(*) FROM facts").fetchone() == (0,)
    finally:
        await hp.crew_stop(crew)


async def _planning(db):
    # A map may itself contain a table called "tables".
    entry = {"columns": {"x": {"type": "integer"}}, "primary_key": ["x"]}
    plan = hp.diff({}, {"tables": entry})
    assert plan["operations"][0]["table"] == "tables"
    wrapped = {"tables": {"numbers": {**entry, "constraints": {
        "positive": {"type": "check", "expression": "x > 0"},
        "unique_x": {"type": "unique", "columns": ["x"]},
    }}}}
    assert hp.validate_schema(wrapped) is None
    plan = hp.diff({}, wrapped)
    result = await hp.apply(plan, wrapped, db, "sqlite")
    assert result["success"], result
    with TestCase().assertRaisesRegex(sqlite3.IntegrityError, "CHECK"):
        db.execute("INSERT INTO numbers VALUES (-1)")
    db.rollback()
    live = await hp.schema_inspect(db, "sqlite", hp.how_to_inspect("sqlite"))
    numbers = next(table for table in live["tables"] if table["name"] == "numbers")
    assert {r["kind"] for r in numbers["constraints"]} >= {"primary_key", "check", "unique"}

    cycle = {name: {"columns": {"id": {"type": "integer", "references": f"{other}.id"}}}
             for name, other in (("a", "b"), ("b", "a"))}
    assert hp.diff({}, cycle)["code"] == "cyclic_operations"
    # A live view without a stored declaration has no dependencies to validate.
    db.execute("CREATE VIEW external_view AS SELECT x FROM numbers")
    inspected = await hp.schema_inspect(db, "sqlite", hp.how_to_inspect("sqlite"))
    assert inspected["views"][0]["declaration"] is None and hp.validate_schema(inspected) is None

    invalid = {"numbers": {"columns": {"x": {"type": "integer", "check": "x > 0 AND x < 3"}}}}
    fault = hp.validate_schema(invalid)
    assert fault["detail"]["checks"] == ["numbers.check_x"]
    assert await hp.apply(plan, invalid, db, "sqlite") == fault
    unsupported = await hp.apply(plan, wrapped, db, "unknown")
    assert unsupported["code"] == "no_such_engine"
    drop = hp.diff({"numbers": entry}, {"numbers": {"columns": {}}})
    refused = await hp.apply(drop, {}, db, "sqlite")
    assert refused["code"] == "schema_invalid" and refused["detail"] == {"table": "numbers"}

    enum = {"type": "text", "literal_values": ["open"]}
    for fields, extra, detail in (
        (enum, {"_hp_enum_jobs_state": entry}, {"table": "_hp_enum_jobs_state"}),
        ({**enum, "literal_values": [1]}, {}, {"table": "_hp_enum_jobs_state"}),
        ({**enum, "references": "numbers.x"}, {}, {"column": "jobs.state"}),
    ):
        schema = {"jobs": {"columns": {"state": fields}}, **extra}
        fault = hp.diff({}, schema)
        assert fault["code"] == "schema_invalid" and fault["detail"] == detail
        assert await hp.apply(plan, schema, db, "sqlite") == fault
    assert db.execute("SELECT * FROM numbers").fetchall() == []


async def _run():
    with closing(sqlite3.connect(":memory:")) as db:
        _check_predicates(db)
        await _catalogue(db)
        await _missing_driver(db)
        await _planning(db)


def run_sqlite_catalogue_law():
    asyncio.run(_run())
    return []
