# scenario: run_append_in_transaction
"""honest-observe law for run_append_in_transaction: the transactional-append orchestrator, driven
against a REAL in-memory sqlite event log (never a mock of our own code), the same integration boundary
laws_ho.py uses. run_append_in_transaction builds the SAME envelope as run_emit through the SAME
build_event and writes it on the CALLER's connection via insert_in_transaction WITHOUT committing
(honest-observe.hd, section 3.3). It:
  (a) returns the Event on a clean insert and leaves the row UNCOMMITTED on the caller's conn, so a
      caller rollback() removes it and a caller commit() keeps it alongside a caller-written row on the
      same connection;
  (b) returns build_event's validation Fault (an empty required field) WITHOUT writing;
  (c) returns a Fault code append_failed as data when the insert reports or raises, never raising,
      leaving the caller's transaction open and untouched.

A Fault is a bare union arm recognized by honest_type.is_fault off the reserved is_err tag; there is no
ok/err envelope. The impure readers (new_event_id, event_timestamp) are non-deterministic, so the
success case asserts STRUCTURAL envelope invariants, never a fixed id or timestamp. The insert failure
is driven honestly through the real boundary -- a BEFORE INSERT trigger (RAISE ABORT) on the present,
queryable event-log table, so next_sequence's read succeeds and ONLY the INSERT fails (the append_failed
path) -- not by patching our code.
"""

import asyncio
import sqlite3

import honest_observe as HO
from honest_type import is_fault


# --- the real sqlite boundary (mirrors laws_ho.py _conn / _create_log, reading the declared schema) ---


def _create_log(conn):
    """Create the honest_event_log table from event_log_schema()'s manifest, so the law never hardcodes
    the coder's columns -- the single declared shape honest-persist's migration would use."""
    manifest = HO.event_log_schema()
    table = manifest["table"]
    columns = ", ".join(f"{col} TEXT" for col in manifest["columns"])
    conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns})")
    conn.commit()


def _conn(create_log=True):
    conn = sqlite3.connect(":memory:")
    if create_log:
        _create_log(conn)
    return conn


def _row_count(conn):
    table = HO.event_log_schema()["table"]
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


_CONTEXT = {"auth": {"caller_id": "u1", "session_id": "s1"}, "meta": {"release": "r1"}}


def _args(event_type="order.placed", aggregate_id="ord-1", payload=None, context=None):
    """The seven positional args of run_append_in_transaction, minus conn (added at the call site):
    event_type, aggregate_type, aggregate_id, payload, context, event_version."""
    return (
        event_type,
        "order",
        aggregate_id,
        {"total": 10} if payload is None else payload,
        _CONTEXT if context is None else context,
        "1.0",
    )


# --- (a) clean insert: returns the Event, writes UNCOMMITTED on the caller's conn --------------------


def _law_clean_insert_returns_event():
    bad = []
    conn = _conn()
    before = _row_count(conn)
    out = asyncio.run(HO.run_append_in_transaction(*_args(), conn))
    after = _row_count(conn)
    if is_fault(out):
        bad.append(f"run_append_in_transaction on a complete event must return the Event, not a Fault: {out}")
        return bad
    # The same envelope as run_emit / build_event: the structural invariants the scenario fixes. The id
    # and timestamp are non-deterministic reads, so they are not pinned to a literal; the carried fields
    # are. event_type is pinned to a concrete non-trivial value so a stub returning {} fails this law.
    for field in ("event_id", "event_type", "timestamp", "sequence", "aggregate_id", "payload", "auth", "meta"):
        if field not in out:
            bad.append(f"the appended envelope is missing required field {field}: {out}")
    if out.get("event_type") != "order.placed":
        bad.append(f"the envelope must carry the given event_type verbatim: {out.get('event_type')!r}")
    if out.get("aggregate_id") != "ord-1":
        bad.append(f"the envelope must carry the given aggregate_id verbatim: {out.get('aggregate_id')!r}")
    if out.get("payload") != {"total": 10}:
        bad.append(f"the envelope must carry the given payload verbatim: {out.get('payload')}")
    if out.get("auth") != {"caller_id": "u1", "session_id": "s1"}:
        bad.append(f"run_append_in_transaction must attach the extracted auth partition verbatim: {out.get('auth')}")
    if out.get("meta") != {"release": "r1"}:
        bad.append(f"run_append_in_transaction must attach the extracted meta partition verbatim: {out.get('meta')}")
    # The insert lands exactly one row on the caller's conn.
    if after - before != 1:
        bad.append(f"run_append_in_transaction must insert exactly one envelope on the caller's conn: {before} -> {after}")
    return bad


def _law_insert_is_uncommitted_rollback_removes_it():
    bad = []
    conn = _conn()
    out = asyncio.run(HO.run_append_in_transaction(*_args(aggregate_id="ord-rb"), conn))
    if is_fault(out):
        bad.append(f"a clean insert must return the Event so the uncommitted-row law can run: {out}")
        return bad
    present = _row_count(conn)
    if present != 1:
        bad.append(f"the inserted row must be visible on the caller's own conn before commit: count {present}")
    # Because run_append_in_transaction NEVER commits, the caller's rollback must remove the row: proof
    # the write sat uncommitted in the caller's transaction (section 3.3).
    conn.rollback()
    after_rollback = _row_count(conn)
    if after_rollback != 0:
        bad.append(f"run_append_in_transaction must leave the insert UNCOMMITTED: a caller rollback must remove it, got count {after_rollback}")
    return bad


def _law_insert_commits_with_caller_rows():
    bad = []
    conn = _conn()
    table = HO.event_log_schema()["table"]
    # The caller writes its OWN row on the SAME conn, in the same open transaction, then appends the
    # event through run_append_in_transaction without committing; one caller commit() must keep BOTH --
    # the event shares the caller's transaction's fate (section 3.3).
    conn.execute(
        f"INSERT INTO {table} (event_id, event_type, aggregate_id) VALUES (?, ?, ?)",
        ("caller-row", "caller.wrote", "ord-commit"),
    )
    out = asyncio.run(HO.run_append_in_transaction(*_args(aggregate_id="ord-commit"), conn))
    if is_fault(out):
        bad.append(f"the clean insert must return the Event so the shared-commit law can run: {out}")
        return bad
    conn.commit()  # the caller owns the commit
    # A fresh connection to... no: :memory: is per-connection, so re-read on the same committed conn.
    kept = _row_count(conn)
    if kept != 2:
        bad.append(f"after the caller commits, both the caller's row and the appended event must remain: count {kept}")
    caller_kept = conn.execute(f"SELECT count(*) FROM {table} WHERE event_id = ?", ("caller-row",)).fetchone()[0]
    if caller_kept != 1:
        bad.append("the caller's own row must survive the shared commit alongside the event")
    event_kept = conn.execute(f"SELECT count(*) FROM {table} WHERE aggregate_id = ? AND event_type = ?", ("ord-commit", "order.placed")).fetchone()[0]
    if event_kept != 1:
        bad.append("the appended event must survive the shared commit alongside the caller's row")
    return bad


# --- (b) empty required field: returns build_event's validation Fault, writes NOTHING ----------------


def _law_empty_required_field_faults_and_writes_nothing():
    bad = []
    conn = _conn()
    before = _row_count(conn)
    # An empty aggregate_id is an empty required envelope field, so build_event returns its validation
    # Fault and run_append_in_transaction returns it WITHOUT writing, leaving the transaction untouched.
    out = asyncio.run(HO.run_append_in_transaction(*_args(aggregate_id=""), conn))
    after = _row_count(conn)
    if not is_fault(out):
        bad.append(f"an empty required field must make run_append_in_transaction return a Fault: {out}")
    elif out.get("is_err") is not True:
        bad.append(f"the build validation Fault must carry the reserved is_err tag true: {out}")
    elif out.get("code") != "empty_required_field":
        bad.append(f"an empty required field must return build_event's code empty_required_field: {out.get('code')!r}")
    if after != before:
        bad.append(f"run_append_in_transaction must write NOTHING when build_event faults: {before} -> {after}")
    return bad


# --- (c) insert failure: returns a Fault code append_failed as data, never raising ------------------


def _law_insert_failure_returns_append_failed_fault():
    bad = []
    # Drive the failure honestly through the real boundary, injected ONLY at the INSERT (section 3.3:
    # append_failed is "when the insert reports or raises a failure"). The event-log table is built
    # normally, so next_sequence's SELECT MAX+1 read -- which the orchestrator runs BEFORE the insert --
    # succeeds and is NOT the thing failing. A BEFORE INSERT trigger on the present, queryable event-log
    # table forces the INSERT (and only the INSERT) to raise at the database, so insert_in_transaction
    # reports a failed WriteOutcome and the orchestrator must surface the append_failed Fault as data,
    # never raise.
    conn = _conn()
    table = HO.event_log_schema()["table"]
    conn.execute(
        f"CREATE TRIGGER block_event_log_insert BEFORE INSERT ON {table} "
        "BEGIN SELECT RAISE(ABORT, 'insert blocked'); END"
    )
    raised = None
    try:
        out = asyncio.run(HO.run_append_in_transaction(*_args(), conn))
    except Exception as exc:  # noqa: BLE001 -- the law checks the orchestrator does NOT raise
        raised = exc
        out = None
    if raised is not None:
        bad.append(f"run_append_in_transaction must return a Fault as data on an insert failure, never raise: raised {type(raised).__name__}: {raised}")
        return bad
    if not is_fault(out):
        bad.append(f"an insert failure must make run_append_in_transaction return a Fault: {out}")
        return bad
    if out.get("is_err") is not True:
        bad.append(f"the append_failed Fault must carry the reserved is_err tag true: {out}")
    if out.get("code") != "append_failed":
        bad.append(f"an insert failure must make run_append_in_transaction return code append_failed: {out.get('code')!r}")
    return bad


_LAWS = {
    "clean_insert_returns_event": _law_clean_insert_returns_event,
    "insert_is_uncommitted_rollback_removes_it": _law_insert_is_uncommitted_rollback_removes_it,
    "insert_commits_with_caller_rows": _law_insert_commits_with_caller_rows,
    "empty_required_field_faults_and_writes_nothing": _law_empty_required_field_faults_and_writes_nothing,
    "insert_failure_returns_append_failed_fault": _law_insert_failure_returns_append_failed_fault,
}


def probe_run_append_in_transaction():
    """run_append_in_transaction builds the same envelope as run_emit and writes it uncommitted on the
    caller's conn: it returns the Event (uncommitted, so a caller rollback removes it and a caller commit
    keeps it with the caller's rows), returns build_event's validation Fault without writing on an empty
    required field, and returns a Fault code append_failed as data without raising on an insert failure."""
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
    bad = probe_run_append_in_transaction()
    for msg in bad:
        print(f"FAIL HO-law [run_append_in_transaction]: {msg}")
    passed = len(_LAWS) - len({m.split(']')[0].lstrip('[') for m in bad})
    print(f"run_append_in_transaction laws: {len(_LAWS) - (1 if bad else 0)}/{len(_LAWS)} law-groups clean, {len(bad)} failures total")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(run())
