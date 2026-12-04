# scenario: append_in_transaction
"""honest-observe law pinning the append_in_transaction door's SEQUENCE-READ-failure path and the
caller's continued transaction control (honest-observe.hd, section 3.3; Adam PR #7 p1). The sibling
laws pin the INSERT-stage failure (laws_append_fault.py: next_sequence succeeds, only the INSERT
fails). This law pins the READ-stage failure: next_sequence's per-aggregate read itself fails, so the
door must return the append_failed Fault as data with a sequence_read stage marker, never raise, write
nothing, and leave the caller's own open transaction entirely under the caller's control.

The failure is driven HONESTLY through the real honest_observe door
(append_in_transaction -> run_append_in_transaction -> next_sequence) against a REAL in-memory sqlite
connection. Nothing of our own code is mocked. The CALLER creates its OWN table and, inside an open
transaction, writes one of its own rows; the event-log table is NEVER created, so next_sequence's
`SELECT ... FROM honest_event_log` fails at the database with a real OperationalError BEFORE any event
envelope is built or written. That is the read-stage failure the .hd fixes:

  next_sequence catches the DB exception and returns a SequenceReadFailed carrying the error string,
  builds no Fault and never raises; run_append_in_transaction branches on is_sequence_read_failed
  BEFORE building the event and returns the append_failed Fault via observe_fault WITHOUT writing
  anything, naming a sequence_read stage marker and carrying the database error in the fault detail,
  leaving the caller's transaction open and untouched to roll back.

What this law pins:
  (a) read-stage Fault, as data, nothing written:
    - append_in_transaction does NOT raise on a sequence-read failure;
    - the return is the fault arm (is_fault true, is_err true) with code == "append_failed";
    - the fault detail names a "sequence_read" stage marker (a reader must be able to tell a
      read-stage failure from the write-stage one) AND carries the non-empty database error string;
    - nothing was written to the event log: the event-log table still does not exist afterward.
  (b) the caller keeps control of its own transaction:
    - the connection is still inside its transaction (sqlite3 conn.in_transaction is True);
    - the caller's own earlier row is still visible on that connection;
    - the connection is still usable (not closed, not auto-rolled-back by observe);
    - the caller can still roll back: after conn.rollback() the caller's earlier row is gone;
    - in a parallel CLEAN run the caller can still commit its own row afterward (its row is durable
      on a fresh read), proving observe neither committed nor rolled back the caller's work.
"""

import asyncio
import sqlite3

import honest_observe as HO
from honest_type import is_fault

# The stage marker the read-stage fault detail must name so a reader can tell a read failure from a
# write failure. A fixed literal, so the marker assertion is a concrete, non-trivial check: a stub or a
# write-stage-only fault carries no such marker.
_READ_STAGE = "sequence_read"

_CONTEXT = {"auth": {"caller_id": "u1", "session_id": "s1"}, "meta": {"release": "r1"}}

# The caller's own table and the one row it writes inside its open transaction, before calling the door.
_CALLER_TABLE = "caller_orders"
_CALLER_ROW_ID = "caller-row-1"


def _caller_conn_in_transaction():
    """A REAL in-memory sqlite connection where the CALLER owns an open transaction: it creates its own
    table and, inside a transaction, inserts one of its own rows, WITHOUT committing. The event-log
    table is deliberately NOT created, so next_sequence's per-aggregate read fails at the database.
    Mirrors the real-sqlite fixture idiom of laws_insert_in_transaction.py / laws_append_fault.py."""
    conn = sqlite3.connect(":memory:")
    # The caller's own schema and one committed baseline, so we can tell the caller's uncommitted row
    # apart from a durable one on a fresh read.
    conn.execute(f"CREATE TABLE {_CALLER_TABLE} (id TEXT)")
    conn.commit()
    # The caller opens a transaction and writes its own row, uncommitted.
    conn.execute(f"INSERT INTO {_CALLER_TABLE} (id) VALUES (?)", (_CALLER_ROW_ID,))
    return conn


def _args(event_type="order.placed", aggregate_id="ord-read-fail-1"):
    """The six positional args of the door before conn: event_type, aggregate_type, aggregate_id,
    payload, context, event_version. A well-formed event, so the only failure is the sequence read."""
    return (event_type, "order", aggregate_id, {"total": 10}, _CONTEXT, "1.0")


def _caller_row_present(conn):
    """True when the caller's own earlier row is visible on this connection."""
    found = conn.execute(
        f"SELECT count(*) FROM {_CALLER_TABLE} WHERE id = ?", (_CALLER_ROW_ID,)
    ).fetchone()[0]
    return found == 1


def _expected_db_error():
    """The EXACT database error string the read-stage fault must carry in detail["detail"].

    The read-stage fault detail the .hd fixes is {"stage": "sequence_read", "detail": <the database
    error>}, where <the database error> is str(exc) of the OperationalError next_sequence catches from
    its per-aggregate read on a connection whose event-log table is absent. We derive that exact string
    HONESTLY from the REAL database, not from observe's code: we issue the SAME per-aggregate read -- the
    read next_sequence's own note describes -- against a fresh connection with the event-log table
    absent, and capture str(exc). The oracle is the sqlite engine itself, not the function under test,
    so this is not a circular oracle: a stub or a wrong-keyed fault cannot make this string appear.

    Independent of observe: we build the SELECT from the public event_log_schema() manifest and run it on
    a bare connection the door never touches. sqlite's missing-table OperationalError message names the
    absent table and is deterministic (no such table: <table>), independent of the aggregate_id."""
    table = HO.event_log_schema()["table"]
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute(
            f"SELECT COALESCE(MAX(sequence), -1) + 1 FROM {table} WHERE aggregate_id = ?",
            ("ord-read-fail-1",),
        ).fetchone()
    except Exception as exc:  # noqa: BLE001 -- we WANT the DB error string the missing table raises
        return str(exc)
    finally:
        conn.close()
    raise AssertionError(
        "law setup error: the per-aggregate read must FAIL when the event-log table is absent, so an "
        "expected database error string can be captured, but it did not raise"
    )


def _event_log_table_exists(conn):
    """True when an event-log table exists on this connection. It must stay absent: nothing was
    written, so the door never created it and never inserted an event row."""
    table = HO.event_log_schema()["table"]
    row = conn.execute(
        "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    return row[0] == 1


def _drive_read_failure():
    """Drive the real door on a conn whose event-log table is absent, so the sequence read fails.
    Returns (raised_exc_or_None, out, conn). The door must return the Fault as data, never raise,
    and leave conn usable."""
    conn = _caller_conn_in_transaction()
    try:
        out = asyncio.run(HO.append_in_transaction(*_args(), conn))
    except Exception as exc:  # noqa: BLE001 -- the law checks the door does NOT raise
        return exc, None, conn
    return None, out, conn


def _law_read_failure_fault_and_nothing_written():
    """(a) On a sequence-read failure the door returns the append_failed Fault as data with a
    sequence_read stage marker and the database error, never raising, and writes nothing to the log."""
    bad = []
    raised, out, conn = _drive_read_failure()

    if raised is not None:
        bad.append(
            "append_in_transaction must return a Fault as data on a sequence-read failure, never raise: "
            f"raised {type(raised).__name__}: {raised}"
        )
        return bad

    if not is_fault(out):
        bad.append(f"a sequence-read failure must make the door return a Fault: {out!r}")
        return bad
    if out.get("is_err") is not True:
        bad.append(f"the read-stage Fault must carry the reserved is_err tag true: {out!r}")
    if out.get("code") != "append_failed":
        bad.append(f"a sequence-read failure must return code append_failed: {out.get('code')!r}")

    # The fault detail names a sequence_read stage marker AND carries the DB error string. The marker is
    # what lets a reader tell a read-stage failure from the write-stage one; a write-stage-only fault, or
    # a stub, carries no such marker, so this is the concrete, non-trivial pin.
    detail = out.get("detail")
    detail_text = repr(detail)
    if _READ_STAGE not in detail_text:
        bad.append(
            f"the read-stage Fault detail must name a {_READ_STAGE!r} stage marker so a reader can tell "
            f"a read-stage failure from a write-stage one: {detail!r}"
        )
    # The DB error string must be carried: the read failed at the database, so the operator sees why.
    # sqlite's missing-table OperationalError message names the absent event-log table.
    table = HO.event_log_schema()["table"]
    if table not in detail_text:
        bad.append(
            "the read-stage Fault detail must carry the database error string naming the failed read "
            f"(the missing {table!r} table): {detail!r}"
        )

    # The read-stage fault carries a non-empty human message: a reader must be told what went wrong and
    # what to do. A blanked message ("" ) is not a fault a reader can act on, so pin it non-empty.
    message = out.get("message")
    if not (isinstance(message, str) and message != ""):
        bad.append(
            "the read-stage Fault must carry a non-empty message naming what went wrong and what to do "
            f"instead: {message!r}"
        )

    # The stage marker lives under the EXACT detail key "stage" with the EXACT value "sequence_read".
    # Exact key access, not a repr substring: if the orchestrator wrote the marker under the wrong key
    # (the "stage" key blanked to ""), detail["stage"] is absent and this fails even though the string
    # "sequence_read" still appears somewhere in repr(detail).
    if not isinstance(detail, dict):
        bad.append(f"the read-stage Fault detail must be a dict so a reader can read its keys: {detail!r}")
    else:
        if detail.get("stage") != _READ_STAGE:
            bad.append(
                f"the read-stage Fault detail must carry the stage marker under the exact key 'stage' "
                f"with value {_READ_STAGE!r} so a reader can tell a read-stage failure from a "
                f"write-stage one by key, not by scanning text: detail.get('stage') is "
                f"{detail.get('stage')!r}"
            )

        # The database error lives under the EXACT detail key "detail" and equals EXACTLY the string the
        # real database raised on the failed per-aggregate read. Exact key access and exact equality: if
        # the orchestrator wrote the error under the wrong key (the "detail" key blanked to ""),
        # detail["detail"] is absent and this fails even though the error text still appears in
        # repr(detail). The expected string comes from the sqlite engine, not from observe.
        expected_db_error = _expected_db_error()
        if detail.get("detail") != expected_db_error:
            bad.append(
                "the read-stage Fault detail must carry the database error string under the exact key "
                f"'detail' equal to the error the failed read raised ({expected_db_error!r}): "
                f"detail.get('detail') is {detail.get('detail')!r}"
            )

    # Nothing was written: the event-log table still does not exist, so no event row was appended.
    if _event_log_table_exists(conn):
        bad.append(
            "a sequence-read failure must write nothing to the log: the event-log table must still be "
            "absent, but it now exists"
        )
    return bad


def _law_caller_keeps_transaction_control():
    """(b) After the read-stage fault the caller keeps full control of its own transaction: the
    connection is still in its transaction, the caller's earlier row is still visible, the connection
    is still usable, and the caller can roll back its own work."""
    bad = []
    raised, out, conn = _drive_read_failure()

    if raised is not None:
        bad.append(
            "append_in_transaction must not raise on a sequence-read failure; the caller cannot keep "
            f"control of a transaction a raise unwound: raised {type(raised).__name__}: {raised}"
        )
        return bad

    # The connection was not closed by observe: a usable read proves it.
    try:
        still_in_tx = conn.in_transaction
    except Exception as exc:  # noqa: BLE001
        bad.append(f"observe must leave the caller's connection usable, not closed: {type(exc).__name__}: {exc}")
        return bad

    # The connection is STILL inside the caller's open transaction: observe neither committed nor
    # rolled back. For sqlite3 a pending write keeps conn.in_transaction True until the caller ends it.
    if still_in_tx is not True:
        bad.append(
            "after a sequence-read fault the caller's connection must still be inside its transaction "
            f"(observe never commits or rolls back): conn.in_transaction is {still_in_tx!r}"
        )

    # The caller's own earlier row is still visible on that connection: observe did not touch it.
    if not _caller_row_present(conn):
        bad.append(
            "after a sequence-read fault the caller's own earlier uncommitted row must still be visible: "
            "observe must leave the caller's transaction untouched"
        )

    # The caller can still roll back its own work: after rollback the earlier row is gone, proving the
    # transaction was live and under the caller's control, not already resolved by observe.
    conn.rollback()
    if _caller_row_present(conn):
        bad.append(
            "the caller must be able to roll back its own transaction after the fault: its earlier row "
            "must be gone after conn.rollback(), but it is still present"
        )
    return bad


def _law_caller_can_commit_after_clean_run():
    """(b, parallel clean run) Observe never owns the caller's commit: in a run with a working event
    log, after the door succeeds the caller can still commit its OWN row and have it durable on a fresh
    read -- proof the door neither committed nor rolled back the caller's work on its behalf."""
    bad = []
    conn = sqlite3.connect(":memory:")
    # The caller's own table and the event-log table both present on one database (the one-database
    # guarantee), both created by the CALLER; the caller's row written inside an open transaction.
    conn.execute(f"CREATE TABLE {_CALLER_TABLE} (id TEXT)")
    manifest = HO.event_log_schema()
    columns = ", ".join(f"{col} TEXT" for col in manifest["columns"])
    conn.execute(f"CREATE TABLE {manifest['table']} ({columns})")
    conn.commit()
    conn.execute(f"INSERT INTO {_CALLER_TABLE} (id) VALUES (?)", (_CALLER_ROW_ID,))

    try:
        out = asyncio.run(HO.append_in_transaction(*_args(aggregate_id="ord-clean-1"), conn))
    except Exception as exc:  # noqa: BLE001
        bad.append(f"append_in_transaction must not raise on a clean run: {type(exc).__name__}: {exc}")
        return bad
    if is_fault(out):
        bad.append(f"a clean transactional append must return the Event, not a Fault: {out!r}")
        return bad

    # The door did NOT commit: the caller still owns the commit, and does it now.
    if conn.in_transaction is not True:
        bad.append(
            "after a clean transactional append the caller's connection must still be in its "
            f"transaction for the caller to commit: conn.in_transaction is {conn.in_transaction!r}"
        )
    conn.commit()

    # The caller's own row is durable on a fresh read on the same database: the caller's commit landed
    # its row (and the event), proving observe left commit to the caller.
    found = conn.execute(
        f"SELECT count(*) FROM {_CALLER_TABLE} WHERE id = ?", (_CALLER_ROW_ID,)
    ).fetchone()[0]
    if found != 1:
        bad.append(
            "after the caller commits, its own row must be durable on a fresh read: observe must leave "
            f"the commit to the caller, got {found} rows"
        )
    return bad


_LAWS = {
    "read_failure_fault_and_nothing_written": _law_read_failure_fault_and_nothing_written,
    "caller_keeps_transaction_control": _law_caller_keeps_transaction_control,
    "caller_can_commit_after_clean_run": _law_caller_can_commit_after_clean_run,
}


def probe_append_read_failure():
    """A sequence-read failure in the transactional-append door returns a typed append_failed Fault as
    data with a sequence_read stage marker and the database error, never raises, writes nothing, and
    leaves the caller in full control of its own transaction to commit or roll back."""
    bad = []
    for name, law in _LAWS.items():
        try:
            msgs = law()
        except Exception as exc:  # noqa: BLE001
            msgs = [f"law raised {type(exc).__name__}: {exc}"]
        for msg in msgs:
            bad.append(f"[{name}] {msg}")
    return bad


def run(_suite_path=None):
    bad = probe_append_read_failure()
    for msg in bad:
        print(f"FAIL HO-law [append_read_failure]: {msg}")
    passed = len(_LAWS) - (1 if bad else 0)
    print(f"append_read_failure laws: {passed}/{len(_LAWS)} law-groups clean, {len(bad)} failures total")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(run())
