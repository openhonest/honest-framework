"""honest-observe generative laws: the I/O emit path driven against a REAL in-memory sqlite event
log (never a mock of our own code), plus the structural invariants of the pure functions whose whole
output the one-line feature scenario does not fix (so a whole-dict value_case would assert a shape the
spec never pinned). The portable value_cases in suite.json carry the fully-fixed pure functions
(extract_auth, extract_meta, build_event-ok, matches, apply_projection); these laws carry the rest.

A Fault here is a bare union arm: a dict with is_err True, code, message, detail, recognized by
honest_type.is_fault off the reserved is_err tag. There is no ok/err envelope. emit, run_emit,
append_event and build_event return Event | Fault (honest-observe.hd, Fault note).

The emit readers new_event_id and event_timestamp read random and the clock, so they are
non-deterministic: the laws assert STRUCTURAL invariants (a fresh id is a non-empty str, two reads
differ; a timestamp is a non-empty str), never a fixed value.
"""

import asyncio
import json
import sqlite3

import honest_observe as HO
from honest_type import is_fault


def _conn():
    """A real in-memory sqlite connection: the integration boundary, not a mock. The event-log table
    is created from the module's own declared schema manifest, so the laws never hardcode the coder's
    columns -- event_log_schema() is the single declared shape honest-persist's migration would use."""
    conn = sqlite3.connect(":memory:")
    _create_log(conn)
    return conn


def _create_log(conn):
    """Create the honest_event_log table from event_log_schema()'s manifest. The manifest names the
    table and its columns; the laws read those names rather than assuming them, so the schema stays the
    one declared shape (honest-observe.hd event_log_schema note, section 10)."""
    manifest = HO.event_log_schema()
    table = manifest["table"]
    columns = ", ".join(f"{col} TEXT" for col in manifest["columns"])
    conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns})")
    conn.commit()


def _row_count(conn):
    table = HO.event_log_schema()["table"]
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


_CONTEXT = {"auth": {"caller_id": "u1", "session_id": "s1"}, "meta": {"release": "r1"}}


def _emit_args(event_type="order.placed", aggregate_id="ord-1", payload=None, context=None):
    return (
        event_type,
        "order",
        aggregate_id,
        {"total": 10} if payload is None else payload,
        _CONTEXT if context is None else context,
        "1.0",
    )


# --- the impure readers (structural, non-deterministic) --------------------------------------------


def _law_new_event_id():
    bad = []
    a = HO.new_event_id()
    b = HO.new_event_id()
    if not isinstance(a, str) or not a:
        bad.append(f"new_event_id must return a fresh non-empty str: {a!r}")
    if a == b:
        bad.append("new_event_id must never reuse an id: two reads returned the same value")
    return bad


def _law_event_timestamp():
    bad = []
    ts = HO.event_timestamp()
    if not isinstance(ts, str) or not ts:
        bad.append(f"event_timestamp must return a non-empty ISO-8601 str: {ts!r}")
    return bad


def _law_next_sequence():
    bad = []
    conn = _conn()
    # next_sequence is a pure read: it derives MAX(sequence)+1 from the log, so a fresh aggregate reads
    # 0 and the value reflects what has been appended. Two bare reads with no append between are equal,
    # not increasing; the per-aggregate increase across appends is what matters, and it holds here and in
    # _law_run_emit_sequence_increases. It never writes (a reader does not write), so it is idempotent.
    first = asyncio.run(HO.next_sequence("agg-A", conn))
    if first != 0:
        bad.append(f"next_sequence for a fresh aggregate must read 0 from the empty log: {first!r}")
    again = asyncio.run(HO.next_sequence("agg-A", conn))
    if again != first:
        bad.append(f"next_sequence is a pure read: two reads with no append between must agree: {first} then {again}")
    event = HO.build_event("t", "1.0", "agg", "agg-A", {}, {}, {}, "eid-seq", "2026-01-01T00:00:00.000000Z", first)
    asyncio.run(HO.append_event(event, HO.event_log_schema(), conn))
    after = asyncio.run(HO.next_sequence("agg-A", conn))
    if after != 1:
        bad.append(f"after one append next_sequence must read 1 (MAX+1 within the aggregate): {after!r}")
    other = asyncio.run(HO.next_sequence("agg-B", conn))
    if other != 0:
        bad.append(f"next_sequence counts independently per aggregate: agg-B must be 0, got {other!r}")
    return bad


# --- the write boundary and the emit path (real log) -----------------------------------------------


def _law_append_event_appends_one():
    bad = []
    conn = _conn()
    event = HO.build_event(
        "order.placed", "1.0", "order", "ord-1", {"total": 10},
        {"caller_id": "u1"}, {"release": "r1"}, "eid-1", "2026-01-01T00:00:00.000000Z", 1,
    )
    if is_fault(event):
        bad.append(f"build_event on complete parts must return an Event, not a Fault: {event}")
        return bad
    before = _row_count(conn)
    out = asyncio.run(HO.append_event(event, HO.event_log_schema(), conn))
    after = _row_count(conn)
    if after - before != 1:
        bad.append(f"append_event must append exactly one row: {before} -> {after}")
    # append_event does only the write: it reports a WriteOutcome, never the Event and never a Fault.
    if is_fault(out):
        bad.append(f"append_event is a terminus boundary: it reports a WriteOutcome, it does not build a Fault: {out}")
    elif out.get("ok") is not True:
        bad.append(f"a clean write must report WriteOutcome ok true: {out}")
    elif out.get("detail") != "":
        bad.append(f"a clean write's WriteOutcome detail must be empty: {out.get('detail')!r}")
    return bad


def _law_append_event_serializes_maps_as_json():
    bad = []
    conn = _conn()
    table = HO.event_log_schema()["table"]
    # Non-trivial maps for the three map columns (payload, auth, meta), each carrying nested structure
    # so the stored form is unambiguous: json.dumps double-quotes and nests, str() of a dict single-
    # quotes. Reading the stored cells back is what pins the serialization append_event must use.
    payload = {"total": 10, "items": ["a", "b"]}
    auth = {"caller_id": "u1", "roles": ["admin", "ops"]}
    meta = {"release": "r1", "flags": {"beta": True}}
    event = HO.build_event(
        "order.placed", "1.0", "order", "ord-json", payload, auth, meta,
        "eid-json", "2026-01-01T00:00:00.000000Z", 0,
    )
    if is_fault(event):
        bad.append(f"build_event on complete parts must return an Event: {event}")
        return bad
    asyncio.run(HO.append_event(event, HO.event_log_schema(), conn))
    row = conn.execute(f"SELECT payload, auth, meta FROM {table} WHERE event_id = ?", ("eid-json",)).fetchone()
    if row is None:
        bad.append("append_event must store the event so its map columns can be read back")
        return bad
    for stored, name, value in zip(row, ("payload", "auth", "meta"), (payload, auth, meta)):
        # The map column must land as JSON (json.dumps), not str(): the stored cell equals the json.dumps
        # form exactly, and loads back to the original dict. Under str() the cell is single-quoted and is
        # not valid JSON, so both checks fail and a mutant dropping a column from _JSON_COLUMNS is caught.
        if stored != json.dumps(value):
            bad.append(f"the {name} map column must be stored as JSON (json.dumps), not str(): got {stored!r}")
            continue
        if json.loads(stored) != value:
            bad.append(f"the stored {name} JSON must round-trip to the original map: {stored!r}")
    return bad


def _law_append_event_failure_outcome():
    bad = []
    conn = _conn()
    conn.close()  # a closed real connection makes the write fail at the boundary
    event = HO.build_event(
        "order.placed", "1.0", "order", "ord-1", {"total": 10},
        {"caller_id": "u1"}, {"release": "r1"}, "eid-2", "2026-01-01T00:00:00.000000Z", 1,
    )
    out = asyncio.run(HO.append_event(event, HO.event_log_schema(), conn))
    # A failed write is a WriteOutcome ok false carrying the error detail, NOT a Fault: the boundary is
    # a terminus and leaves fault construction to run_emit.
    if is_fault(out):
        bad.append(f"append_event must not build a Fault on failure; it reports a WriteOutcome: {out}")
        return bad
    if out.get("ok") is not False:
        bad.append(f"a failed write must report WriteOutcome ok false: {out}")
    if not out.get("detail"):
        bad.append(f"a failed write's WriteOutcome must carry the error detail for run_emit to put in the fault: {out}")
    return bad


def _law_run_emit_append_failure_builds_fault():
    bad = []
    conn = _conn()
    conn.execute("PRAGMA query_only = ON")  # reads (next_sequence) still work; only the append write fails
    out = asyncio.run(HO.run_emit(*_emit_args(), conn))
    # run_emit, the orchestrator, reads the failed WriteOutcome and builds the emit_failed Fault via
    # observe_fault (a forward orchestrator -> pure call), since the boundary may not build it.
    if not is_fault(out):
        bad.append(f"run_emit must return a Fault when the append fails: {out}")
    elif out.get("is_err") is not True:
        bad.append(f"the emit_failed Fault must carry the reserved is_err tag true: {out}")
    elif out.get("code") != "emit_failed":
        bad.append(f"a failed append must make run_emit return code emit_failed: {out.get('code')!r}")
    return bad


def _law_run_emit_appends_and_returns_event():
    bad = []
    conn = _conn()
    before = _row_count(conn)
    out = asyncio.run(HO.run_emit(*_emit_args(), conn))
    after = _row_count(conn)
    if is_fault(out):
        bad.append(f"run_emit on a complete event must return the appended Event: {out}")
        return bad
    if after - before != 1:
        bad.append(f"run_emit must append exactly one complete envelope: {before} -> {after}")
    for field in ("event_id", "event_type", "timestamp", "sequence", "aggregate_id", "payload", "auth", "meta"):
        if field not in out:
            bad.append(f"the appended envelope is missing required field {field}: {out}")
    if out.get("event_type") != "order.placed":
        bad.append(f"run_emit must carry the given event_type: {out.get('event_type')!r}")
    if out.get("auth") != {"caller_id": "u1", "session_id": "s1"}:
        bad.append(f"run_emit must attach the extracted auth partition verbatim: {out.get('auth')}")
    if out.get("meta") != {"release": "r1"}:
        bad.append(f"run_emit must attach the extracted meta partition verbatim: {out.get('meta')}")
    return bad


def _law_run_emit_sequence_increases():
    bad = []
    conn = _conn()
    a = asyncio.run(HO.run_emit(*_emit_args(aggregate_id="ord-9"), conn))
    b = asyncio.run(HO.run_emit(*_emit_args(aggregate_id="ord-9"), conn))
    if is_fault(a) or is_fault(b):
        bad.append(f"two emits into one aggregate must both succeed: {a}, {b}")
        return bad
    if not (isinstance(a.get("sequence"), int) and isinstance(b.get("sequence"), int)):
        bad.append(f"the envelope sequence must be an int: {a.get('sequence')!r}, {b.get('sequence')!r}")
    elif not b["sequence"] > a["sequence"]:
        bad.append(f"sequence must increase within one aggregate_id: {a['sequence']} then {b['sequence']}")
    return bad


def _law_run_emit_empty_required_field_faults_and_writes_nothing():
    bad = []
    conn = _conn()
    before = _row_count(conn)
    out = asyncio.run(HO.run_emit(*_emit_args(event_type=""), conn))
    after = _row_count(conn)
    if not is_fault(out):
        bad.append(f"an empty required field must make run_emit return a Fault: {out}")
    elif out.get("is_err") is not True:
        bad.append(f"the build Fault must carry is_err true: {out}")
    elif out.get("code") != "empty_required_field":
        bad.append(f"an empty required field must carry code empty_required_field: {out.get('code')!r}")
    if after != before:
        bad.append(f"run_emit must write nothing when build_event faults: {before} -> {after}")
    return bad


def _law_emit_delegates_to_run_emit():
    bad = []
    conn = _conn()
    before = _row_count(conn)
    out = asyncio.run(HO.emit(*_emit_args(), conn))
    after = _row_count(conn)
    if is_fault(out):
        bad.append(f"emit on a complete event must return the appended Event: {out}")
        return bad
    if after - before != 1:
        bad.append(f"emit is the one door: it must append exactly one envelope: {before} -> {after}")
    if out.get("event_type") != "order.placed":
        bad.append(f"emit must return the appended Event run_emit produced: {out}")
    return bad


# --- build_event's fault arm (only the code/is_err are fixed by the scenario) ----------------------


def _law_build_event_empty_required_field():
    bad = []
    out = HO.build_event(
        "", "1.0", "order", "ord-1", {"total": 10},
        {"caller_id": "u1"}, {"release": "r1"}, "eid-1", "2026-01-01T00:00:00.000000Z", 1,
    )
    if not is_fault(out):
        bad.append(f"build_event with an empty required field must return a Fault arm: {out}")
        return bad
    if out.get("is_err") is not True:
        bad.append(f"the build Fault must carry the reserved is_err tag true: {out}")
    if out.get("code") != "empty_required_field":
        bad.append(f"the build Fault must carry code empty_required_field: {out.get('code')!r}")
    # The detail names the empty field so emit can say which one, and the message names it too.
    if out.get("detail") != {"fields": ["event_type"]}:
        bad.append(f"the build Fault detail must name the empty required fields: {out.get('detail')}")
    if "event_type" not in out.get("message", ""):
        bad.append(f"the build Fault message must name the empty field: {out.get('message')!r}")
    return bad


def _law_observe_fault():
    bad = []
    # observe_fault is the single fault constructor; its whole record is pinned (a law, because mutation
    # runs the laws, not the value cases): the reserved is_err tag true, and the code, message and detail
    # carried through verbatim.
    fault = HO.observe_fault("emit_failed", "the append failed; retry", {"error": "boom"})
    expected = {"is_err": True, "code": "emit_failed", "message": "the append failed; retry", "category": "server", "results": [], "detail": {"error": "boom"}}
    if fault != expected:
        bad.append(f"observe_fault must build exactly the fault record: got {fault}")
    if not is_fault(fault):
        bad.append(f"observe_fault's record must be recognized by is_fault: {fault}")
    return bad


# --- event_log_schema (the table and the named indexes are fixed) ---------------------------------


def _law_event_log_schema():
    bad = []
    manifest = HO.event_log_schema()
    if is_fault(manifest):
        bad.append(f"event_log_schema is pure and returns the manifest, not a fault: {manifest}")
        return bad
    # The whole manifest is a fixed declared shape, so every field is pinned exactly: the table name,
    # the envelope columns in order, the four projection-filter indexes with their names and columns,
    # and the append_only mark honest-persist reads to reject update and delete. Pinning the whole
    # value is what lets a dropped column name, a renamed index, or a flipped append_only be caught.
    expected = {
        "table": "honest_event_log",
        "columns": ["event_id", "event_type", "event_version", "timestamp", "sequence",
                    "aggregate_type", "aggregate_id", "payload", "auth", "meta"],
        "indexes": [
            {"name": "ix_event_log_event_type", "columns": ["event_type"]},
            {"name": "ix_event_log_aggregate", "columns": ["aggregate_type", "aggregate_id"]},
            {"name": "ix_event_log_timestamp", "columns": ["timestamp"]},
            {"name": "ix_event_log_aggregate_sequence", "columns": ["aggregate_id", "sequence"]},
        ],
        "append_only": True,
    }
    if manifest != expected:
        bad.append(f"the event-log manifest must be the one declared shape exactly: got {manifest}")
    return bad


_LAWS = {
    "new_event_id": _law_new_event_id,
    "event_timestamp": _law_event_timestamp,
    "next_sequence": _law_next_sequence,
    "append_event_appends_one": _law_append_event_appends_one,
    "append_event_serializes_maps_as_json": _law_append_event_serializes_maps_as_json,
    "append_event_failure_outcome": _law_append_event_failure_outcome,
    "run_emit_appends_and_returns_event": _law_run_emit_appends_and_returns_event,
    "run_emit_append_failure_builds_fault": _law_run_emit_append_failure_builds_fault,
    "run_emit_sequence_increases": _law_run_emit_sequence_increases,
    "run_emit_empty_required_field": _law_run_emit_empty_required_field_faults_and_writes_nothing,
    "emit_delegates_to_run_emit": _law_emit_delegates_to_run_emit,
    "build_event_empty_required_field": _law_build_event_empty_required_field,
    "observe_fault": _law_observe_fault,
    "event_log_schema": _law_event_log_schema,
}


def run():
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
    print(f"HO laws: {passed} passed, {len(failed)} failed, {len(_LAWS)} total")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(run())
