"""Exercise both Observe doors with Persist §7 named parameters and awaited dict rows."""

import json
from contextlib import closing

import honest_observe as HO
from laws_ho import _conn, _emit_args


class QueryConnection:
    """Expose the in-memory log through Persist's caller-owned connection contract."""

    def __init__(self, db):
        self.db = db

    async def execute(self, sql, params):
        assert isinstance(params, dict), "Persist queries bind named parameters"
        cursor = self.db.execute(sql, params)
        names = [field[0] for field in cursor.description or ()]
        return {"rows": [dict(zip(names, row)) for row in cursor], "rowcount": cursor.rowcount}

    async def begin(self):
        self.db.execute("BEGIN")

    async def commit(self):
        self.db.commit()

    async def rollback(self):
        self.db.rollback()


async def probe_dbapi_commit():
    with closing(_conn()) as db:
        event = await HO.emit(*_emit_args(), db)
        assert event.get("sequence") == 0, event
        assert not db.in_transaction, "emit left the DB-API insert uncommitted"
    return []


async def probe_query_connection():
    with closing(_conn()) as db:
        conn = QueryConnection(db)
        for aggregate, sequence in (("a", 0), ("b", 0), ("a", 1)):
            event = await HO.emit(*_emit_args(aggregate_id=aggregate), conn)
            assert event.get("sequence") == sequence, event
            assert not db.in_transaction, "emit left the insert uncommitted"
            row = db.execute("SELECT aggregate_id, sequence, payload FROM honest_event_log WHERE event_id = ?",
                             (event["event_id"],)).fetchone()
            assert row and (row[0], int(row[1]), json.loads(row[2])) == (aggregate, sequence, {"total": 10}), row

        await conn.begin()
        event = await HO.append_in_transaction(*_emit_args(aggregate_id="a"), conn)
        assert event.get("sequence") == 2, event
        assert db.in_transaction and db.execute("SELECT count(*) FROM honest_event_log").fetchone() == (4,)
        await conn.rollback()
        assert await HO.next_sequence("a", conn) == 2
    return []


async def probe_query_failures():
    with closing(_conn()) as db:
        conn = QueryConnection(db)
        db.execute("CREATE TRIGGER reject BEFORE INSERT ON honest_event_log "
                   "BEGIN SELECT RAISE(ABORT, 'insert denied'); END")
        for door, code in ((HO.emit, "emit_failed"), (HO.append_in_transaction, "append_failed")):
            await conn.begin()
            fault = await door(*_emit_args(), conn)
            assert fault["code"] == code and fault["detail"] == {"detail": "insert denied"}, fault
            assert db.in_transaction
            await conn.rollback()
        db.execute("DROP TABLE honest_event_log")
        for door, code in ((HO.emit, "emit_failed"), (HO.append_in_transaction, "append_failed")):
            fault = await door(*_emit_args(), conn)
            assert fault["code"] == code and fault["detail"]["stage"] == "sequence_read", fault
            assert "no such table" in fault["detail"]["detail"], fault
    return []


async def probe_commit_failure():
    with closing(_conn()) as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("CREATE TABLE parent (id INTEGER PRIMARY KEY)")
        db.execute("CREATE TABLE child (id INTEGER REFERENCES parent DEFERRABLE INITIALLY DEFERRED)")
        db.execute("INSERT INTO child VALUES (1)")
        fault = await HO.emit(*_emit_args(), QueryConnection(db))
        assert fault["code"] == "emit_failed" and "FOREIGN KEY" in fault["detail"]["detail"], fault
    return []
