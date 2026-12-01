# scenario: append_in_transaction
"""honest-observe generative law for the append_in_transaction door, driven against a REAL in-memory
sqlite event log (never a mock of our own code), mirroring laws_ho.py.

The scenario (specs/features/honest-observe.feature, subject append_in_transaction) fixes the
no-commit contract end to end: append_in_transaction appends one event on the CALLER's own conn,
inside the transaction the caller already opened, and does NOT commit. So after a successful call the
row is present on that conn but uncommitted -- conn.rollback() makes it gone, conn.commit() lands it
in the log alongside a row the caller itself wrote on the same conn. The returned Event is the same
envelope emit would build (same build_event), so the laws assert STRUCTURAL invariants (the required
envelope fields are present; the carried event_type matches) rather than the non-deterministic
event_id/timestamp/sequence values the scenario never pins. On an insert failure the door returns a
Fault as DATA, identified by its code alone (code append_failed), never raises, and leaves the
caller's transaction open and untouched. An empty required field returns build_event's own validation fault
without writing.

A Fault here is a bare union arm: a dict with is_err True, code, message, detail, recognized by
honest_type.is_fault off the reserved is_err tag. There is no ok/err envelope.
"""

import asyncio
import sqlite3

import honest_observe as HO
from honest_type import is_fault


def _conn():
    """A real in-memory sqlite connection: the integration boundary, not a mock. The event-log table
    and a caller-owned table are both created from one connection so the one-database guarantee holds
    (the event log and the caller's rows share one database reached through this conn)."""
    conn = sqlite3.connect(":memory:")
    _create_log(conn)
    _create_caller_table(conn)
    return conn


def _create_log(conn):
    """Create the honest_event_log table from event_log_schema()'s manifest, as laws_ho.py does, so
    the laws never hardcode the coder's columns."""
    manifest = HO.event_log_schema()
    table = manifest["table"]
    columns = ", ".join(f"{col} TEXT" for col in manifest["columns"])
    conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns})")
    conn.commit()


def _create_caller_table(conn):
    """A table the caller owns, standing in for honest-alerts' delivery rows. The point of the door is
    that an event appended through it shares the fate of rows the caller writes on this same conn."""
    conn.execute("CREATE TABLE IF NOT EXISTS caller_rows (id TEXT)")
    conn.commit()


def _row_count(conn):
    table = HO.event_log_schema()["table"]
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


_CONTEXT = {"auth": {"caller_id": "u1", "session_id": "s1"}, "meta": {"release": "r1"}}


def _args(event_type="order.placed", aggregate_id="ord-1", payload=None, context=None, event_version="1.0"):
    """The door's positional args in declared order:
    (event_type, aggregate_type, aggregate_id, payload, context, event_version, conn)."""
    return (
        event_type,
        "order",
        aggregate_id,
        {"total": 10} if payload is None else payload,
        _CONTEXT if context is None else context,
        event_version,
    )


# --- the no-commit contract end to end (real log, caller-held conn) --------------------------------


def _law_append_in_transaction_uncommitted_rolls_back():
    """A successful append leaves the event present on the caller's conn but UNCOMMITTED: a
    conn.rollback() makes the event gone from the log (the caller owns commit and rollback)."""
    bad = []
    conn = _conn()
    before = _row_count(conn)
    event = asyncio.run(HO.append_in_transaction(*_args(aggregate_id="ord-rb"), conn))
    if is_fault(event):
        bad.append(f"append_in_transaction on a complete event must return the appended Event, not a Fault: {event}")
        return bad
    # The row is visible on the caller's own open transaction before any commit.
    if _row_count(conn) - before != 1:
        bad.append(f"the event must be present (uncommitted) on the caller's conn after append: {before} -> {_row_count(conn)}")
    # The door did NOT commit: rolling back the caller's transaction makes the event gone.
    conn.rollback()
    if _row_count(conn) != before:
        bad.append(f"append_in_transaction must NOT commit: a caller rollback must remove the event: {before} -> {_row_count(conn)}")
    return bad


def _law_append_in_transaction_commits_with_caller_rows():
    """A successful append sits uncommitted until the caller commits; when the caller commits, the
    event is in the log TOGETHER with a row the caller itself wrote on the same conn."""
    bad = []
    conn = _conn()
    before = _row_count(conn)
    # The caller writes its own row on this conn, in the same open transaction.
    conn.execute("INSERT INTO caller_rows (id) VALUES (?)", ("caller-1",))
    event = asyncio.run(HO.append_in_transaction(*_args(aggregate_id="ord-commit"), conn))
    if is_fault(event):
        bad.append(f"append_in_transaction on a complete event must return the appended Event: {event}")
        return bad
    # Caller commits: event and caller row land together.
    conn.commit()
    if _row_count(conn) - before != 1:
        bad.append(f"after the caller commits the event must be present in the log: {before} -> {_row_count(conn)}")
    caller_count = conn.execute("SELECT count(*) FROM caller_rows WHERE id = ?", ("caller-1",)).fetchone()[0]
    if caller_count != 1:
        bad.append(f"the caller's own row must land in the same committed transaction: count {caller_count}")
    return bad


def _law_append_in_transaction_same_envelope_as_emit():
    """The door builds the exact same envelope as emit through the same build_event: the returned
    Event carries the required envelope fields and the given event_type. Structural, because the
    event_id/timestamp/sequence are non-deterministic and the scenario never pins their values."""
    bad = []
    conn = _conn()
    event = asyncio.run(HO.append_in_transaction(*_args(event_type="order.shipped", aggregate_id="ord-env"), conn))
    if is_fault(event):
        bad.append(f"append_in_transaction on a complete event must return the appended Event: {event}")
        return bad
    for field in ("event_id", "event_type", "timestamp", "sequence", "aggregate_id", "payload", "auth", "meta"):
        if field not in event:
            bad.append(f"the appended envelope is missing required field {field}: {event}")
    if event.get("event_type") != "order.shipped":
        bad.append(f"the envelope must carry the given event_type: {event.get('event_type')!r}")
    if event.get("aggregate_id") != "ord-env":
        bad.append(f"the envelope must carry the given aggregate_id: {event.get('aggregate_id')!r}")
    # The context's auth and meta partitions are extracted onto the envelope, same as emit.
    if event.get("auth") != {"caller_id": "u1", "session_id": "s1"}:
        bad.append(f"the envelope must carry the extracted auth partition verbatim: {event.get('auth')}")
    if event.get("meta") != {"release": "r1"}:
        bad.append(f"the envelope must carry the extracted meta partition verbatim: {event.get('meta')}")
    conn.rollback()
    return bad


def _law_append_in_transaction_insert_failure_faults_as_data():
    """On an insert failure the door returns a Fault as DATA, identified by its code alone
    (code append_failed), never raises, and leaves the caller's transaction open and untouched to roll back."""
    bad = []
    conn = _conn()
    # The caller holds an open transaction with its own uncommitted row.
    conn.execute("INSERT INTO caller_rows (id) VALUES (?)", ("caller-open",))
    # Make the event-log insert fail at the real boundary without touching the caller's transaction:
    # a read-only pragma lets reads (next_sequence) work but makes the INSERT into the log fail.
    conn.execute("PRAGMA query_only = ON")
    out = asyncio.run(HO.append_in_transaction(*_args(aggregate_id="ord-fail"), conn))
    if not is_fault(out):
        bad.append(f"append_in_transaction must return a Fault as data when the insert fails, not {out!r}")
        return bad
    if out.get("is_err") is not True:
        bad.append(f"the append_failed Fault must carry the reserved is_err tag true: {out}")
    if out.get("code") != "append_failed":
        bad.append(f"a failed insert must make the door return code append_failed: {out.get('code')!r}")
    # The caller's transaction is open and untouched: its own row is still rollback-able.
    conn.execute("PRAGMA query_only = OFF")
    still = conn.execute("SELECT count(*) FROM caller_rows WHERE id = ?", ("caller-open",)).fetchone()[0]
    if still != 1:
        bad.append(f"the door must leave the caller's own uncommitted row in the open transaction: count {still}")
    conn.rollback()
    gone = conn.execute("SELECT count(*) FROM caller_rows WHERE id = ?", ("caller-open",)).fetchone()[0]
    if gone != 0:
        bad.append(f"the caller's transaction must still be open to roll back after a Fault: count {gone}")
    return bad


def _law_append_in_transaction_empty_required_field_faults_without_writing():
    """An empty required field returns build_event's own validation fault (code empty_required_field)
    without writing, leaving the caller's transaction untouched."""
    bad = []
    conn = _conn()
    before = _row_count(conn)
    out = asyncio.run(HO.append_in_transaction(*_args(event_type=""), conn))
    if not is_fault(out):
        bad.append(f"an empty required field must make the door return a Fault: {out}")
    elif out.get("is_err") is not True:
        bad.append(f"the validation Fault must carry is_err true: {out}")
    elif out.get("code") != "empty_required_field":
        bad.append(f"an empty required field must carry build_event's code empty_required_field: {out.get('code')!r}")
    if _row_count(conn) != before:
        bad.append(f"the door must write nothing when build_event faults: {before} -> {_row_count(conn)}")
    return bad


_LAWS = {
    "append_in_transaction_uncommitted_rolls_back": _law_append_in_transaction_uncommitted_rolls_back,
    "append_in_transaction_commits_with_caller_rows": _law_append_in_transaction_commits_with_caller_rows,
    "append_in_transaction_same_envelope_as_emit": _law_append_in_transaction_same_envelope_as_emit,
    "append_in_transaction_insert_failure_faults_as_data": _law_append_in_transaction_insert_failure_faults_as_data,
    "append_in_transaction_empty_required_field_faults_without_writing": _law_append_in_transaction_empty_required_field_faults_without_writing,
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
        print(f"FAIL append_in_transaction-law [{name}]: {msgs}")
    print(f"append_in_transaction laws: {passed} passed, {len(failed)} failed, {len(_LAWS)} total")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(run())
