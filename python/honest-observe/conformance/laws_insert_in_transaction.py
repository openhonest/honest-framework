# scenario: insert_in_transaction
"""honest-observe generative law for insert_in_transaction: the second non-committing write boundary,
driven against a REAL in-memory sqlite connection (never a mock of our own code) exactly as laws_ho.py
drives append_event. The scenario (specs/features/honest-observe.feature, subject insert_in_transaction)
fixes the behaviour this law pins:

  - it inserts ONE built envelope into the event log on the CALLER's connection, inside the open
    transaction, and does NOT commit: the row is present on the SAME conn before any commit (uncommitted
    read), conn.rollback() removes it (zero rows), and a caller conn.commit() lands it so it survives a
    fresh read;
  - like append_event it does only the write and returns a thin WriteOutcome: ok true / detail "" on a
    clean insert, ok false carrying the error detail when the insert reports or raises;
  - it constructs NO Fault and does NOT raise to the caller (run_append_in_transaction owns the fault).

The event under test is built through the module's OWN build_event (its ok arm), so the test inserts the
real envelope, not a hand-rolled dict; the event-log table is created from the module's OWN
event_log_schema() manifest, so the columns are never hardcoded. Both idioms are reused from laws_ho.py.
"""

import asyncio
import sqlite3

import honest_observe as HO
from honest_type import is_fault


def _conn():
    """A real in-memory sqlite connection: the integration boundary, not a mock. The event-log table is
    created from the module's own declared schema manifest (same idiom as laws_ho.py _conn/_create_log)."""
    conn = sqlite3.connect(":memory:")
    _create_log(conn)
    return conn


def _create_log(conn):
    manifest = HO.event_log_schema()
    table = manifest["table"]
    columns = ", ".join(f"{col} TEXT" for col in manifest["columns"])
    conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns})")
    conn.commit()


def _row_count(conn):
    table = HO.event_log_schema()["table"]
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def _event(event_id="eid-tx-1", aggregate_id="ord-tx", sequence=0):
    """A valid Event via the module's own build_event (its ok arm), mirroring laws_ho.py."""
    event = HO.build_event(
        "order.placed", "1.0", "order", aggregate_id, {"total": 10},
        {"caller_id": "u1"}, {"release": "r1"}, event_id, "2026-01-01T00:00:00.000000Z", sequence,
    )
    return event


# --- the non-committing write boundary (real log) --------------------------------------------------


def _law_insert_in_transaction_non_committing_write():
    """A clean insert writes exactly one uncommitted row visible on the same conn, reports WriteOutcome
    ok true with empty detail, and does NOT commit: the caller's rollback removes it, the caller's commit
    lands it so it survives a fresh read."""
    bad = []
    conn = _conn()
    event = _event()
    if is_fault(event):
        bad.append(f"build_event on complete parts must return an Event, not a Fault: {event}")
        return bad

    before = _row_count(conn)
    out = asyncio.run(HO.insert_in_transaction(event, HO.event_log_schema(), conn))
    after = _row_count(conn)

    # Returns a thin WriteOutcome, never a Fault, never the Event.
    if is_fault(out):
        bad.append(f"insert_in_transaction is a boundary terminus: it reports a WriteOutcome, it does not build a Fault: {out}")
        return bad
    if out.get("ok") is not True:
        bad.append(f"a clean insert must report WriteOutcome ok true: {out}")
    if out.get("detail") != "":
        bad.append(f"a clean insert's WriteOutcome detail must be empty: {out.get('detail')!r}")

    # Exactly one row, visible on the SAME conn before any commit (uncommitted, in the open transaction).
    if after - before != 1:
        bad.append(f"insert_in_transaction must insert exactly one row, visible uncommitted on the same conn: {before} -> {after}")

    # It did NOT commit: the caller's rollback removes the just-inserted row (zero added).
    conn.rollback()
    rolled = _row_count(conn)
    if rolled != before:
        bad.append(f"insert_in_transaction must not commit: a caller rollback must remove the inserted row, {before} -> {after} -> {rolled}")

    return bad


def _law_insert_in_transaction_caller_commit_lands_row():
    """It never commits on its own, so the row only survives when the CALLER commits: after a clean
    insert and a caller conn.commit(), the row is present on a fresh read on the same database."""
    bad = []
    conn = _conn()
    event = _event(event_id="eid-tx-commit")
    if is_fault(event):
        bad.append(f"build_event on complete parts must return an Event: {event}")
        return bad
    table = HO.event_log_schema()["table"]

    out = asyncio.run(HO.insert_in_transaction(event, HO.event_log_schema(), conn))
    if is_fault(out) or out.get("ok") is not True:
        bad.append(f"a clean insert must report WriteOutcome ok true: {out}")
        return bad

    conn.commit()  # the CALLER owns the commit; now the row must be durable.
    found = conn.execute(f"SELECT count(*) FROM {table} WHERE event_id = ?", ("eid-tx-commit",)).fetchone()[0]
    if found != 1:
        bad.append(f"after a caller commit the inserted envelope must be present exactly once: {found}")
    return bad


def _law_insert_in_transaction_never_self_commits():
    """It never commits on its own: a rollback right after a successful insert, with NO caller commit
    between, leaves zero rows -- proof the function did not commit itself."""
    bad = []
    conn = _conn()
    event = _event(event_id="eid-tx-nocommit")
    if is_fault(event):
        bad.append(f"build_event on complete parts must return an Event: {event}")
        return bad

    out = asyncio.run(HO.insert_in_transaction(event, HO.event_log_schema(), conn))
    if is_fault(out) or out.get("ok") is not True:
        bad.append(f"a clean insert must report WriteOutcome ok true: {out}")
        return bad

    conn.rollback()  # no caller commit happened; if the function self-committed, the row would survive.
    remaining = _row_count(conn)
    if remaining != 0:
        bad.append(f"insert_in_transaction must not self-commit: a rollback with no caller commit must leave zero rows, got {remaining}")
    return bad


def _law_insert_in_transaction_failure_outcome():
    """On a failing insert (a conn whose event-log table was never created, so the INSERT reports or
    raises) it returns a WriteOutcome ok false carrying the error detail, and does NOT raise and does NOT
    construct a Fault."""
    bad = []
    conn = sqlite3.connect(":memory:")  # deliberately NOT _create_log: the event-log table is absent.
    event = _event(event_id="eid-tx-fail")
    if is_fault(event):
        bad.append(f"build_event on complete parts must return an Event: {event}")
        return bad

    try:
        out = asyncio.run(HO.insert_in_transaction(event, HO.event_log_schema(), conn))
    except Exception as exc:
        bad.append(f"insert_in_transaction must not raise to the caller; it returns a WriteOutcome as data: raised {type(exc).__name__}: {exc}")
        return bad

    if is_fault(out):
        bad.append(f"insert_in_transaction must not build a Fault on failure; it reports a WriteOutcome (run_append_in_transaction owns the fault): {out}")
        return bad
    if out.get("ok") is not False:
        bad.append(f"a failed insert must report WriteOutcome ok false: {out}")
    if not out.get("detail"):
        bad.append(f"a failed insert's WriteOutcome must carry the error detail for run_append_in_transaction to put in the fault: {out}")
    return bad


_LAWS = {
    "insert_in_transaction_non_committing_write": _law_insert_in_transaction_non_committing_write,
    "insert_in_transaction_caller_commit_lands_row": _law_insert_in_transaction_caller_commit_lands_row,
    "insert_in_transaction_never_self_commits": _law_insert_in_transaction_never_self_commits,
    "insert_in_transaction_failure_outcome": _law_insert_in_transaction_failure_outcome,
}


def run(_suite_path=None):
    failed = {}
    for name, law in _LAWS.items():
        try:
            msgs = law()
        except Exception as exc:
            msgs = [f"law raised {type(exc).__name__}: {exc}"]
        if msgs:
            failed[name] = msgs
    passed = len(_LAWS) - len(failed)
    for name, msgs in failed.items():
        print(f"FAIL HO-law [{name}]: {msgs}")
    print(f"insert_in_transaction laws: {passed} passed, {len(failed)} failed, {len(_LAWS)} total")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(run())
