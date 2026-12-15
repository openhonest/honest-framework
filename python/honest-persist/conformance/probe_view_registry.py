"""Inert SQLite round trip for a View and its private registry row."""

import asyncio
from contextlib import closing
import json
import sqlite3

from honest_persist import difference, how_to_inspect, how_to_write, order_operations, spell_operation
from honest_persist._inspect import schema_inspect
from honest_persist.io import query_run_together
from honest_persist.types import is_fault
from honest_persist.view_registry import view_registry_store


def _visible_items():
    empty_condition = {"each": {}, "any_of": [], "none_of": []}
    return {
        "name": "visible items",
        "declaration": {
            "model": "items", "wanted": "all", "columns": ["name"],
            "condition": empty_condition, "order": {"position": "ascending", "name": "descending"},
            "grouping": [], "having": empty_condition, "paging": None,
            "rows": None, "shaping": "dictionaries", "across": None,
        },
        "freshness": "refreshed when asked",
        "cadence": {"interval_seconds": 60.0, "deadline_seconds": 5.0},
        "attempts_allowed": 3,
    }


async def probe_view_registry():
    view = _visible_items()
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("CREATE TABLE items (name TEXT, position INTEGER)")
        conn.execute("INSERT INTO items VALUES ('first', 1)")
        conn.commit()
        baseline = await schema_inspect(conn, "sqlite", how_to_inspect("sqlite"))
        operations = difference(baseline, {**baseline, "views": [view]})
        assert [operation["kind"] for operation in operations] == ["create_view"]
        created = spell_operation(operations[0], "sqlite", False)
        assert not is_fault(created), created
        applied = await query_run_together(conn, "sqlite", created, how_to_write("sqlite"))
        assert not is_fault(applied), applied
        live = await schema_inspect(conn, "sqlite", how_to_inspect("sqlite"))
        assert live == {**baseline, "views": [view]}, live
        assert list(live["views"][0]["declaration"]["order"]) == ["position", "name"]
        assert difference(live, {**baseline, "views": [view]}) == []
        assert conn.execute('SELECT name FROM "visible items"').fetchall() == [("first",)]
        invalid_rows = [
            "{broken", json.dumps({**view, "name": "different"}),
            json.dumps({**view, "cadence": {"interval_seconds": 1}}),
            json.dumps({**view, "declaration": {"model": "items"}}),
            json.dumps({**view, "attempts_allowed": True}),
            '{"name":"duplicate",' + json.dumps(view)[1:],
        ]
        for invalid in invalid_rows:
            conn.execute("UPDATE _hp_object SET definition = ?", (invalid,))
            refused = await schema_inspect(conn, "sqlite", how_to_inspect("sqlite"))
            assert is_fault(refused) and refused["code"] == "invalid_view_definition", refused
        conn.execute("UPDATE _hp_object SET definition = ?", (json.dumps(view),))
        conn.commit()
        replacement = {**view, "declaration": {**view["declaration"], "order": {"name": "ascending"}}}
        changed = order_operations(difference(live, {**baseline, "views": [replacement]}))
        assert [operation["kind"] for operation in changed] == ["drop_view", "create_view"]
        statements = [statement for operation in changed for statement in spell_operation(operation, "sqlite", False)]
        applied = await query_run_together(conn, "sqlite", statements, how_to_write("sqlite"))
        assert not is_fault(applied), applied
        live = await schema_inspect(conn, "sqlite", how_to_inspect("sqlite"))
        assert live == {**baseline, "views": [replacement]}
        dropped = difference(live, baseline)
        assert [operation["kind"] for operation in dropped] == ["drop_view"]
        applied = await query_run_together(
            conn, "sqlite", spell_operation(dropped[0], "sqlite", False), how_to_write("sqlite")
        )
        assert not is_fault(applied), applied
        assert await schema_inspect(conn, "sqlite", how_to_inspect("sqlite")) == baseline

        conn.execute("INSERT INTO _hp_object VALUES (?, 'trigger', '{}')", (view["name"],))
        conn.commit()
        refused = await query_run_together(conn, "sqlite", created, how_to_write("sqlite"))
        assert is_fault(refused), refused
        assert await schema_inspect(conn, "sqlite", how_to_inspect("sqlite")) == baseline
        assert conn.execute("SELECT kind FROM _hp_object").fetchall() == [("trigger",)]

        malformed = view_registry_store({**view, "attempts_allowed": float("nan")}, "sqlite")
        assert is_fault(malformed) and malformed["code"] == "invalid_view_definition"
        pg = view_registry_store(view, "postgresql")
        assert "VALUES ($1, 'view', $2)" in pg[1]["text"], pg
        assert list(pg[1]["parameters"]) == ["name", "definition"]
        assert json.loads(pg[1]["parameters"]["definition"]) == view


def run_view_registry_law():
    asyncio.run(probe_view_registry())
    return []


async def probe_turso_registry(target):
    """An unreadable registry and an invalid view must never look like an empty catalogue."""
    from honest_persist import query_run_statement, session_close_connection, session_open_connection

    conn = await session_open_connection(target, "turso", 1)
    try:
        inspector = how_to_inspect("turso")
        view = _visible_items()
        declaration = view["declaration"]
        operation, = difference({"tables": [], "views": []}, {"tables": [], "views": [view]})
        write = {**view, "declaration": {**declaration, "wanted": "insert"}}
        result = spell_operation({**operation, "view": write}, "turso", False)
        assert is_fault(result) and result["code"] == "view_not_a_question"
        malformed = {**view, "declaration": {**declaration, "columns": "name"}}
        refused = view_registry_store(malformed, "turso")
        assert is_fault(refused) and refused["code"] == "invalid_view_definition"

        valid = view_registry_store(view, "turso")
        applied = await query_run_together(conn, "turso", valid, how_to_write("turso"))
        assert not is_fault(applied), applied
        assert (await schema_inspect(conn, "turso", inspector))["views"] == [view]
        for value in (json.dumps(malformed), json.dumps({**view, "declaration": {
                **declaration, "condition": {"each": {}}}}), b"{}"):
            updated = await query_run_statement(conn, "turso", {
                "text": "UPDATE _hp_object SET definition = ?", "parameters": {"value": value}})
            assert updated == 1, updated
            result = await schema_inspect(conn, "turso", inspector)
            assert is_fault(result) and result["code"] == "invalid_view_definition", result
        renamed = await query_run_statement(conn, "turso", {
            "text": "ALTER TABLE _hp_object RENAME COLUMN definition TO lost", "parameters": {}})
        assert not is_fault(renamed), renamed
        result = await schema_inspect(conn, "turso", inspector)
        assert is_fault(result) and result["code"] == "inspection_refused" and "view registry" in result["message"]
    finally:
        await session_close_connection(conn)
    return []


if __name__ == "__main__":
    run_view_registry_law()
    print("PASS: view create, exact inspect, repeat diff, corrupt registry refusal, and drop")
