# scenario: run_emit (the emit path's sequence-read-failure Fault)
"""honest-observe emit-path sequence-read-failure Fault: when the per-aggregate sequence read fails,
emit returns a typed Fault as data and NEVER raises, and nothing is written (honest-observe.hd
run_emit / next_sequence notes, section 3, 3.2; PR #7 p1).

The run_emit note fixes this read-stage path exactly: run_emit branches next_sequence's
`int | SequenceReadFailed` return via is_sequence_read_failed BEFORE building the event; on a
SequenceReadFailed it "builds the emit_failed Fault via observe_fault WITHOUT writing anything, putting
the database error from the arm's detail into the fault and naming a sequence_read stage marker in the
fault detail so a reader can tell a read-stage failure from a write-stage failure, and it returns that
Fault; nothing is written to the log, so there is no partial append." next_sequence's note fixes the
trigger: "an OperationalError from a missing event-log table inside the caller's open transaction" is
caught at the boundary and returned as a SequenceReadFailed carrying the error in detail.

This is a laws file, not a value case, because the failure is driven through the REAL I/O emit path
against a real in-memory sqlite connection whose event-log table is absent inside an OPEN transaction,
so the sequence read genuinely fails at the database boundary (not a mock of our own code). It drives
the REAL door emit(...) -- awaited -- and asserts the typed fault arm emit returns as data.

Non-vacuous / stub check: if run_emit's body were a stub `return []` (or returned anything that is not
the fault arm), probe_emit_read_failure_returns_typed_fault's is_fault / code / stage / db-error
assertions all fail. And the load-bearing distinction from the WRITE-stage emit_failed Fault
(laws_emit_fault.py) is the detail's "stage" marker == "sequence_read": a run_emit that built the
emit_failed Fault from the append path (no stage marker, or stage "append") fails the stage assertion,
so this probe pins the READ stage specifically.

RED today: next_sequence runs a bare conn.execute, so the OperationalError escapes emit as a raise
instead of being caught and returned as a SequenceReadFailed the orchestrator turns into a Fault. So
`asyncio.run(emit(...))` raises OperationalError here rather than returning the fault arm, and the
probe's own run catches that and records it as a failure (emit must NOT raise).
"""

import asyncio
import sqlite3

import honest_observe as HO
from honest_type import is_fault


_TABLE = "honest_event_log"

_CONTEXT = {"auth": {"caller_id": "u1", "session_id": "s1"}, "meta": {"release": "r1"}}


def _emit_args(event_type="order.placed", aggregate_id="ord-read-fail"):
    """A well-formed event: every required field non-empty, so build_event would NOT fault -- the only
    thing that fails in this run is the sequence read, which is what this scenario pins."""
    return (event_type, "order", aggregate_id, {"total": 10}, _CONTEXT, "1.0")


def _conn_open_txn_no_table():
    """A REAL in-memory sqlite connection inside an OPEN transaction with NO event-log table: the
    integration boundary, not a mock. isolation_level=None + an explicit BEGIN opens the transaction;
    the event-log table is never created, so next_sequence's SELECT raises OperationalError
    'no such table: honest_event_log' at the database boundary -- the exact read-stage failure the
    next_sequence note names."""
    conn = sqlite3.connect(":memory:")
    conn.isolation_level = None
    conn.execute("BEGIN")
    return conn


def _table_absent(conn):
    """True when the event-log table still does not exist -- the proof nothing was appended: a run_emit
    that wrote would have had to create or write the table, and a partial append would leave it. Read
    from sqlite_master, which is readable even inside the open transaction."""
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (_TABLE,)
    ).fetchall()
    return rows == []


def probe_emit_read_failure_returns_typed_fault():
    """When the sequence read fails (missing event-log table inside the caller's open transaction),
    emit does NOT raise: it returns the emit_failed Fault arm whose detail names the sequence_read
    stage and carries the database error string, and nothing is appended."""
    bad = []
    conn = _conn_open_txn_no_table()

    # emit must NOT raise: the failure travels in the return value as a bare union arm. A raise here is
    # the current red -- today next_sequence lets the OperationalError escape past the door.
    try:
        out = asyncio.run(HO.emit(*_emit_args(), conn))
    except Exception as exc:
        bad.append(
            "emit must NOT raise on a failed sequence read; it must return the emit_failed Fault as "
            f"data: it raised {type(exc).__name__}: {exc}"
        )
        return bad

    # It is the fault arm: is_fault true / the reserved is_err tag true, with code emit_failed.
    if not is_fault(out):
        bad.append(f"a failed sequence read must make emit return the Fault arm (is_fault true): {out!r}")
        return bad
    if out.get("is_err") is not True:
        bad.append(f"the emit_failed Fault must carry the reserved is_err tag true: {out!r}")
    if out.get("code") != "emit_failed":
        bad.append(
            f"a failed sequence read must make emit return code emit_failed: {out.get('code')!r}"
        )

    detail = out.get("detail", {})
    if not isinstance(detail, dict):
        bad.append(f"the emit_failed Fault detail must be a map: {detail!r}")
        return bad

    # The detail NAMES the read stage with a sequence_read marker, so a reader can tell a read-stage
    # failure from a write-stage one (the write-stage emit_failed Fault in laws_emit_fault.py carries no
    # such marker). The marker appears as a "stage" value "sequence_read".
    if detail.get("stage") != "sequence_read":
        bad.append(
            "the read-stage emit_failed Fault detail must name the read stage with "
            f"stage == 'sequence_read' (distinct from the append path): {detail!r}"
        )

    # The detail carries the actual database error string from the failed read -- the OperationalError
    # message the missing table produced. The full detail-map shape (which key holds it) is not fixed by
    # the note, so this asserts the known error substring appears somewhere in the detail's string
    # values rather than pinning a key the spec never named.
    db_error = "no such table: honest_event_log"
    carried = any(isinstance(v, str) and db_error in v for v in detail.values())
    if not carried:
        bad.append(
            f"the emit_failed Fault detail must carry the database error string {db_error!r} from the "
            f"failed read: {detail!r}"
        )

    # The read-stage fault detail shape the run_emit note fixes is
    # {"stage": "sequence_read", "detail": <the database error from the SequenceReadFailed arm>}:
    # the database error from the arm's detail is carried under the "detail" key, NOT just somewhere in
    # the map. So detail["detail"] must be the string holding that error. This pins the key: if the
    # read-stage fault built the detail dict under a blank "" key instead of "detail", the error moves
    # out from under "detail" and this fails (KeyError via .get -> None, or a value that is not the
    # error string), while the substring-anywhere check above would still pass.
    carried_under_key = detail.get("detail")
    if not (isinstance(carried_under_key, str) and db_error in carried_under_key):
        bad.append(
            "the read-stage emit_failed Fault detail must carry the database error from the "
            "SequenceReadFailed arm under the 'detail' key "
            f"(detail['detail'] must be the string holding {db_error!r}): {detail!r}"
        )

    # The fault carries a human message sentence (the Fault record's message field), a non-empty string
    # naming what went wrong: the read-stage message the orchestrator builds. This pins that the message
    # is present and not blank, so blanking the read-stage message f-string to "" fails here.
    message = out.get("message")
    if not (isinstance(message, str) and message != ""):
        bad.append(
            "the read-stage emit_failed Fault must carry a non-empty message string naming the "
            f"sequence-read failure: {out.get('message')!r}"
        )

    # Nothing was written: the event-log table still does not exist, so there was no partial append.
    if not _table_absent(conn):
        bad.append(
            "a failed sequence read must write nothing: the event-log table must still not exist "
            "after emit returns the Fault"
        )

    return bad
