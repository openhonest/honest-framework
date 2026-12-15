import asyncio
import sqlite3

from honest_alerts import store


def probe_message_id_parts():
    parts = store.message_id_parts(123_999_999, b"\x01\x02", b"\x01\x02\x03\x04\x05\x06\x07\x08")
    expected = {"unix_ms": 123, "random_a": 0x0102, "random_b": 0x0102030405060708}
    return [] if parts == expected else [f"expected {expected!r}, got {parts!r}"]


def probe_query_one():
    conn = sqlite3.connect(":memory:")
    try:
        result = store.query_one(conn, "SELECT ? UNION ALL SELECT 'second'", ("first",))
        absent = store.query_one(conn, "SELECT 1 WHERE 0", ())
    finally:
        conn.close()
    return [] if result == ("first",) and absent is None else [f"unexpected raw rows: {result!r}, {absent!r}"]


def probe_query_all():
    conn = sqlite3.connect(":memory:")
    try:
        rows = store.query_all(conn, "SELECT 7 UNION ALL SELECT 3")
    finally:
        conn.close()
    return [] if rows == [(7,), (3,)] else [f"unexpected rows: {rows!r}"]


def probe_select_columns():
    sql = store.select_columns("example", ["second", "first"])
    return [] if sql == "SELECT second, first FROM example" else [f"unexpected SQL: {sql!r}"]


def probe_registered_type_query():
    sql = store.registered_type_query("example")
    expected = "SELECT message_type, message_versions FROM example WHERE message_type = ?"
    return [] if sql == expected else [f"unexpected lookup: {sql!r}"]


def probe_decode_routes():
    columns = ["route_id", "message_type", "sender_type", "channels", "escalation", "priority"]
    rows = [
        ("r1", "work.*", None, '[{"channel": "sms"}]', '{"delay": 5}', "9"),
        ("r2", "work.done", "actor", "[]", None, 3),
    ]
    actual = store.decode_routes(columns, rows)
    expected = [
        dict(route_id="r1", message_type="work.*", sender_type=None,
             channels=[{"channel": "sms"}], escalation={"delay": 5}, priority=9),
        dict(route_id="r2", message_type="work.done", sender_type="actor",
             channels=[], escalation=None, priority=3),
    ]
    return [] if actual == expected else [f"unexpected routes: {actual!r}"]


def probe_prepare_insert():
    sql, values = store.prepare_insert("alert_registered_types", {
        "message_versions": ["2", "1"], "message_type": "work.requested",
    })
    expected_sql = "INSERT INTO alert_registered_types (message_type, message_versions) VALUES (?, ?)"
    expected_values = ("work.requested", '["2", "1"]')
    return [] if (sql, values) == (expected_sql, expected_values) else [f"unexpected insert: {sql!r}, {values!r}"]


def probe_read_delivery_uuid():
    first, second = store.read_delivery_uuid(), store.read_delivery_uuid()
    return [] if first.version == second.version == 4 and first != second else ["expected fresh version 4 UUIDs"]


def probe_registration_refusal():
    conn = sqlite3.connect(":memory:")
    try:
        observed = store.registration_refusal(conn)
    finally:
        conn.close()
    expected = sqlite3.IntegrityError, ()
    actual = observed, store.registration_refusal(object())
    return [] if actual == expected else [f"unexpected advertised error types: {actual!r}"]


def probe_execute_insert():
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY)")
        sql = "INSERT INTO items (id) VALUES (?)"
        success = store.execute_insert(conn, sql, (5,), sqlite3.IntegrityError)
        refusal = store.execute_insert(conn, sql, (5,), sqlite3.IntegrityError)
        rows = conn.execute("SELECT id FROM items").fetchall()
        try:
            store.execute_insert(conn, "INSERT INTO missing VALUES (?)", (6,), sqlite3.IntegrityError)
        except sqlite3.OperationalError:
            propagated = True
        else:
            propagated = False
    finally:
        conn.close()
    if success is True and type(refusal) is sqlite3.IntegrityError and rows == [(5,)] and propagated:
        return []
    return [f"unexpected insert evidence: {success!r}, {refusal!r}, {rows!r}, {propagated}"]


def probe_refused_insert():
    value = store.refused_insert(sqlite3.IntegrityError("duplicate registration"))
    expected = {"ok": False, "reason": "duplicate registration"}
    return [] if value == expected else [f"unexpected refusal: {value!r}"]


def probe_begin_outcome():
    observations = [
        ("active", {"answer": "active", "detail": None}),
        ("acquired", {"answer": "acquired", "detail": None}),
        ("driver_managed", {"answer": "unavailable", "detail": "autocommit=False keeps a transaction open at all times"}),
        (sqlite3.OperationalError("locked"), {"answer": "unavailable", "detail": "locked"}),
    ]
    return [
        f"unexpected observation for {raw!r}: {result!r}"
        for raw, expected in observations
        if (result := store.begin_outcome(raw)) != expected
    ]


def probe_finish_send():
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO items VALUES (5)")
        committed = store.finish_send(conn, store.commit_owned, "ok")
        conn.execute("INSERT INTO items VALUES (6)")
        rolled = store.finish_send(conn, store.rollback_owned, "rolled_back")
        rows = conn.execute("SELECT id FROM items").fetchall()
    finally:
        conn.close()
    return [] if (committed, rolled, rows) == ({"ok": True}, {"rolled_back": True}, [(5,)]) else [
        f"unexpected outcomes or rows: {committed!r}, {rolled!r}, {rows!r}"
    ]


def probe_finish_outcome():
    error = sqlite3.OperationalError("database is locked")
    actual = store.finish_outcome(error, "ok"), store.finish_outcome(True, "rolled_back")
    expected = {"detail": "database is locked"}, {"rolled_back": True}
    return [] if actual == expected else [f"unexpected transaction outcomes: {actual!r}"]


async def probe_append_attempt():
    cancelled = asyncio.CancelledError("request cancelled")
    conn = object()
    args = ("alert.sent", "alert", "id", {"subject": "test"}, {"sender": "actor"}, "1", conn)

    async def echo(*received):
        return received

    async def cancel(*received):
        raise cancelled

    returned = await store.append_attempt(echo, *args)
    interrupted = await store.append_attempt(cancel, *args)
    return [] if returned == args and interrupted is cancelled else ["append changed the arguments or cancellation"]


def probe_rollback_failure_note():
    note = store.rollback_failure_note("not authorized")
    return [] if note == "Alert send rollback failed: not authorized" else [f"unexpected note: {note!r}"]


def probe_note_rollback_failure():
    cancellation = asyncio.CancelledError()
    store.note_rollback_failure(cancellation, "first")
    store.note_rollback_failure(cancellation, "second")
    return [] if cancellation.__notes__ == ["first", "second"] else [f"unexpected notes: {cancellation.__notes__!r}"]
