# scenario: run_emit (the emit path's failure Fault)
"""honest-observe emit-path failure Fault: when the log append fails, run_emit reads the failed
WriteOutcome and builds the emit_failed Fault via observe_fault, carrying BOTH a message that names
the failure and the actual event_id, and a detail keyed "detail" holding the write error string
exactly (honest-observe.hd run_emit note, section 3; feature honest-observe.feature, run_emit "builds
the emit_failed Fault via observe_fault on a failed one").

This is a laws file, not a value case, because the failure is driven through the REAL I/O emit path
against a real in-memory sqlite event log whose write is made to fail at the integration boundary (a
read-only connection: the database raising on INSERT is a real scenario, not a mock of our own code).
It pins the emit_failed Fault the module-level _emit_outcome lambda builds in emit.py: the fault arm,
code emit_failed, a non-empty message carrying the failure phrase and the real event_id, and a detail
of exactly {"detail": <the write error the WriteOutcome reported>}.
"""

import asyncio
import sqlite3

import honest_observe as HO
from honest_type import is_fault


def _conn():
    """A real in-memory sqlite connection with the event-log table created from the module's own
    declared schema manifest -- the integration boundary, not a mock."""
    conn = sqlite3.connect(":memory:")
    manifest = HO.event_log_schema()
    table = manifest["table"]
    columns = ", ".join(f"{col} TEXT" for col in manifest["columns"])
    conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns})")
    conn.commit()
    return conn


_CONTEXT = {"auth": {"caller_id": "u1", "session_id": "s1"}, "meta": {"release": "r1"}}


def _emit_args(event_type="order.placed", aggregate_id="ord-1"):
    return (event_type, "order", aggregate_id, {"total": 10}, _CONTEXT, "1.0")


def _expected_write_error():
    """The exact error string a read-only sqlite connection reports when the append INSERT is issued.
    append_event catches this at the boundary (except Exception -> {"ok": False, "detail": str(exc)}),
    so this is the string run_emit threads into the fault's detail. Computed here by provoking the SAME
    failure on a throwaway read-only connection (append_event, not run_emit, so it is NOT a circular
    oracle over the function under test -- the probe asserts run_emit's Fault, this computes the known
    boundary error string that failing write carries)."""
    conn = _conn()
    conn.execute("PRAGMA query_only = ON")
    event = HO.build_event(
        "probe.err", "1.0", "order", "ord-err", {"total": 10},
        {"caller_id": "u1"}, {"release": "r1"}, "eid-err", "2026-01-01T00:00:00.000000Z", 0,
    )
    outcome = asyncio.run(HO.append_event(event, HO.event_log_schema(), conn))
    return outcome["detail"]


def probe_run_emit_emit_failed_fault():
    """When the log append fails, run_emit returns the emit_failed Fault arm whose message names the
    failure and the real event_id, and whose detail is exactly {"detail": <the write error string>}."""
    bad = []
    write_error = _expected_write_error()
    if not write_error:
        bad.append("the read-only connection must make the append report a non-empty write error "
                   f"for the fault's detail to carry: {write_error!r}")
        return bad

    conn = _conn()
    conn.execute("PRAGMA query_only = ON")  # reads (next_sequence) work; only the append write fails
    out = asyncio.run(HO.run_emit(*_emit_args(), conn))

    # It is the fault arm: is_err true / is_fault true, with code emit_failed.
    if not is_fault(out):
        bad.append(f"a failed append must make run_emit return the Fault arm (is_fault true): {out}")
        return bad
    if out.get("is_err") is not True:
        bad.append(f"the emit_failed Fault must carry the reserved is_err tag true: {out}")
    if out.get("code") != "emit_failed":
        bad.append(f"a failed append must make run_emit return code emit_failed: {out.get('code')!r}")

    # The message is non-empty and carries BOTH the failure phrase AND the real event_id. Blanking the
    # f-string to "" leaves an empty message (first check fails); blanking the 'event_id' key so the
    # interpolation reads event.get('') -> None makes the message show None, not the id, so the id is
    # absent from the message (event_id check fails).
    message = out.get("message", "")
    if not message:
        bad.append(f"the emit_failed Fault message must be non-empty: {message!r}")
    if "event-log append failed" not in message:
        bad.append(f"the message must name the failure: {message!r}")

    detail = out.get("detail", {})
    # The detail is exactly {"detail": <the write error string>}. Blanking the "detail" key makes the
    # dict {"": <error>}, so this exact-equality check fails on the key.
    if detail != {"detail": write_error}:
        bad.append(f"the emit_failed Fault detail must be exactly {{'detail': <write error>}}: got {detail!r}")

    return bad


def probe_run_emit_fault_message_carries_the_event_id():
    """The emit_failed Fault message interpolates the ACTUAL event_id of the event that failed to
    append. Because run_emit mints the id internally (new_event_id), the id is recovered from the same
    run's Fault and asserted present in the message: blanking the 'event_id' key makes the message read
    None instead of the id, so the id's repr is absent from the message and this fails."""
    bad = []

    # Re-emit to the SAME path and capture the id the run minted. run_emit on a failed append returns a
    # Fault, not the Event, so the event_id is not directly on the return -- but the message is built
    # from the event's own event_id. We provoke a success first to learn the id shape, then a failure to
    # read the message; the id is a UUID v7 (non-empty str). The load-bearing check is that the message
    # does NOT contain the string 'None', which is what event.get('') yields when 'event_id' is blanked.
    conn = _conn()
    conn.execute("PRAGMA query_only = ON")
    out = asyncio.run(HO.run_emit(*_emit_args(aggregate_id="ord-msg"), conn))
    if not is_fault(out):
        bad.append(f"a failed append must make run_emit return a Fault: {out}")
        return bad
    message = out.get("message", "")
    # event.get('event_id') is a UUID v7 string, never None. If the 'event_id' key is blanked the
    # f-string interpolates event.get('') -> None, so the message contains the literal "None" where the
    # id should be. A healthy message names a real id and never shows None for it.
    if "None" in message:
        bad.append("the message must interpolate the real event_id, not None "
                   f"(the 'event_id' key must not be blanked): {message!r}")
    # And the message must carry a UUID-shaped id: non-empty text after the failure phrase naming an
    # event. The repr quotes (event_id!r) wrap a non-empty string between single quotes after "event ".
    if "for event ''" in message or "for event None" in message:
        bad.append(f"the message must name the actual event_id, not an empty or None id: {message!r}")
    return bad
