"""Shared real-driver fixtures for the send-transaction ownership laws. Not a laws file.

Every database is an in-memory sqlite database. It is opened through the memdb VFS so that a second
connection can read what the connection under test committed. Failures are produced by sqlite itself:
an authorizer refuses BEGIN or ROLLBACK, a trigger aborts an insert, and a deferred foreign key makes
COMMIT fail with the transaction still open.
"""

import asyncio
import sqlite3
import uuid

import honest_observe as HO

from laws_run_send import _create_event_log, _create_from_manifest, _seed, _table_manifest

AUTOCOMMIT_SUPPORTED = hasattr(sqlite3.Connection, "autocommit")
DELIVERIES = _table_manifest("alert_deliveries")["table"]
EVENTS = HO.event_log_schema()["table"]

# (name, connect keyword arguments). The autocommit mode exists on Python 3.12 and later.
LEGACY_MODES = [("legacy default isolation_level", {}), ("legacy isolation_level None", {"isolation_level": None})]
AUTOCOMMIT_MODES = [("autocommit=True", {"autocommit": True})] if AUTOCOMMIT_SUPPORTED else []
ALL_MODES = LEGACY_MODES + AUTOCOMMIT_MODES

_BLOCKERS = {
    "delivery": [f"CREATE TRIGGER block_delivery BEFORE INSERT ON {DELIVERIES} "
                 f"BEGIN SELECT RAISE(ABORT, 'delivery-row write blocked'); END"],
    "append": [f"CREATE TRIGGER block_append BEFORE INSERT ON {EVENTS} "
               f"BEGIN SELECT RAISE(ABORT, 'event-log append blocked'); END"],
    "commit": ["CREATE TABLE fk_parent (id INTEGER PRIMARY KEY)",
               "CREATE TABLE fk_child (parent INTEGER REFERENCES fk_parent(id) DEFERRABLE INITIALLY DEFERRED)",
               f"CREATE TRIGGER block_commit AFTER INSERT ON {EVENTS} BEGIN INSERT INTO fk_child VALUES (404); END"],
    "none": [],
}


def database(blocker):
    """A seeded in-memory database. Returns (uri, keeper); the keeper reads committed state."""
    uri = f"file:/tx-{uuid.uuid4().hex}?vfs=memdb"
    keeper = sqlite3.connect(uri, uri=True)
    for name in ("alert_routes", "alert_deliveries", "alert_registered_types"):
        _create_from_manifest(keeper, _table_manifest(name))
    _create_event_log(keeper)
    _seed(keeper)
    keeper.execute("CREATE TABLE caller_rows (id TEXT)")
    for statement in _BLOCKERS[blocker]:
        keeper.execute(statement)
    keeper.commit()
    return uri, keeper


def connect(uri, kwargs):
    conn = sqlite3.connect(uri, uri=True, **kwargs)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def watch(conn, refused):
    """Install an authorizer that records every action sqlite prepares and refuses the transaction
    operations named in refused. Returns the live record: transaction operation names and 'INSERT'."""
    seen = []

    def authorizer(action, arg1, arg2, db_name, trigger):
        if action == sqlite3.SQLITE_TRANSACTION:
            seen.append(arg1)
            return sqlite3.SQLITE_DENY if arg1 in refused else sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_INSERT:
            seen.append("INSERT")
        return sqlite3.SQLITE_OK

    conn.set_authorizer(authorizer)
    return seen


def hold_caller_row(conn, kwargs):
    """Leave one uncommitted caller row in a transaction the caller opened."""
    if kwargs.get("autocommit") is True or kwargs.get("isolation_level", "") is None:
        conn.execute("BEGIN")
    conn.execute("INSERT INTO caller_rows VALUES ('caller')")


def caller_rows(conn):
    return conn.execute("SELECT count(*) FROM caller_rows").fetchone()[0]


def committed(keeper):
    """(delivery rows, alert.sent events) a second connection reads."""
    deliveries = keeper.execute(f"SELECT count(*) FROM {DELIVERIES}").fetchone()[0]
    events = keeper.execute(f"SELECT count(*) FROM {EVENTS} WHERE event_type = 'alert.sent'").fetchone()[0]
    return deliveries, events


def attempt(function, *args):
    """Await one boundary call. Returns (value, None), or (None, text) when it raised."""
    try:
        return asyncio.run(function(*args)), None
    except Exception as error:
        return None, f"raised {type(error).__name__}: {error}"


def expect(bad, name, label, got, wanted):
    if got != wanted:
        bad.append(f"{name}: {label} -> {got!r}, expected {wanted!r}")
