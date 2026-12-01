# scenario: run_append_in_transaction
"""honest-observe law pinning the CONTENT of the transaction-path failure Fault -- the append_failed
Fault the transaction path returns when the insert on the caller's connection fails (honest-observe.hd,
section 3.3; feature subjects run_append_in_transaction / append_in_transaction). The sibling laws
(laws_run_append_in_transaction.py, laws_insert_in_transaction.py) already exercise this path and pin the
Fault's code; this law pins the two fields those do not: the message f-string and the detail dict, the
three mutation-gate survivors on the module-level _append_outcome lambda.

The failure is driven HONESTLY through the real honest_observe door (append_in_transaction ->
run_append_in_transaction -> insert_in_transaction), against a REAL in-memory sqlite connection whose
INSERT fails at the database: a BEFORE INSERT trigger (RAISE ABORT with a KNOWN message) on the present,
queryable event-log table. The table is created normally, so next_sequence's MAX+1 read (run BEFORE the
insert) succeeds and ONLY the INSERT fails -- the append_failed path. Nothing of our own code is mocked;
the boundary fails for real, insert_in_transaction catches the DB exception and reports
WriteOutcome ok false carrying str(exc), and the orchestrator must build the append_failed Fault from it.

Because RAISE(ABORT, 'insert blocked') surfaces as a sqlite exception whose str() is exactly
"insert blocked", that is the known error string insert_in_transaction puts in outcome["detail"], so the
law can assert the Fault's detail equals {"detail": "insert blocked"} EXACTLY -- a concrete, non-trivial
literal, which is what lets the detail-key mutant ({"": ...}) and a stub be caught.

What this law pins, and the survivor each assertion kills:
  - the Fault is the fault arm (is_fault true, is_err true) with code "append_failed";
  - its message is NON-EMPTY and contains the failure phrase
    "transactional insert on the caller's connection failed"  (kills: message f-string blanked to "");
  - its message contains the ACTUAL event_id value carried in the envelope
    (kills: 'event_id' key blanked -> event.get("") is None, so the message interpolates None, not the id);
  - its detail equals {"detail": "insert blocked"} EXACTLY, by key and value
    (kills: the "detail" dict key blanked -> detail becomes {"": "insert blocked"}, which != expected).
"""

import asyncio
import re
import sqlite3

import honest_observe as HO
from honest_type import is_fault


# The known message RAISE(ABORT, ...) surfaces as; sqlite's str(exc) is exactly this phrase, so it is the
# error string insert_in_transaction carries into the WriteOutcome detail and the orchestrator puts in the
# Fault's detail. A fixed literal, so detail-equality is a concrete non-trivial assertion.
_INSERT_ERROR = "insert blocked"

_CONTEXT = {"auth": {"caller_id": "u1", "session_id": "s1"}, "meta": {"release": "r1"}}

# The failure phrase the message f-string must contain (from the _append_outcome message), the fragment
# that disappears when the f-string is blanked to "".
_FAILURE_PHRASE = "transactional insert on the caller's connection failed"


def _failing_conn():
    """A REAL in-memory sqlite connection with the event-log table created normally (so next_sequence's
    read succeeds) but a BEFORE INSERT trigger that makes ONLY the INSERT raise at the database with a
    KNOWN message -- the real DB-failure scenario, not a mock of our code. Mirrors the failing-connection
    idiom in laws_run_append_in_transaction.py."""
    conn = sqlite3.connect(":memory:")
    manifest = HO.event_log_schema()
    table = manifest["table"]
    columns = ", ".join(f"{col} TEXT" for col in manifest["columns"])
    conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns})")
    conn.execute(
        f"CREATE TRIGGER block_event_log_insert BEFORE INSERT ON {table} "
        f"BEGIN SELECT RAISE(ABORT, '{_INSERT_ERROR}'); END"
    )
    conn.commit()
    return conn


def _args(event_type="order.placed", aggregate_id="ord-fault-1"):
    """The six positional args of the door before conn: event_type, aggregate_type, aggregate_id,
    payload, context, event_version."""
    return (event_type, "order", aggregate_id, {"total": 10}, _CONTEXT, "1.0")


def _drive_append_fault():
    """Drive the real door with a failing insert and return (raised_exc_or_None, out). The door must
    return the Fault as data, never raise."""
    conn = _failing_conn()
    try:
        out = asyncio.run(HO.append_in_transaction(*_args(), conn))
    except Exception as exc:  # noqa: BLE001 -- the law checks the door does NOT raise
        return exc, None
    return None, out


def _law_append_fault_message_and_detail():
    """The append_failed Fault's message and detail are exactly what _append_outcome builds: the message
    names the transactional-insert failure AND carries the event's own event_id, and the detail is
    {"detail": <the known insert error string>}."""
    bad = []
    raised, out = _drive_append_fault()
    if raised is not None:
        bad.append(
            "append_in_transaction must return a Fault as data on an insert failure, never raise: "
            f"raised {type(raised).__name__}: {raised}"
        )
        return bad
    if not is_fault(out):
        bad.append(f"an insert failure must make the door return a Fault: {out}")
        return bad

    # The fault arm, by the reserved tag and the specific code.
    if out.get("is_err") is not True:
        bad.append(f"the append_failed Fault must carry the reserved is_err tag true: {out}")
    if out.get("code") != "append_failed":
        bad.append(f"an insert failure must return code append_failed: {out.get('code')!r}")

    message = out.get("message")

    # Message is non-empty and carries the failure phrase: kills the message f-string blanked to "".
    if not message:
        bad.append(f"the append_failed Fault message must be non-empty: {message!r}")
    elif _FAILURE_PHRASE not in message:
        bad.append(
            f"the append_failed Fault message must name the failure ({_FAILURE_PHRASE!r}): {message!r}"
        )

    # Message carries the ACTUAL event_id, not None: kills the 'event_id' key blanked so event.get("")
    # yields None and the message interpolates None. We learn the real id from the same failed run would
    # not surface the Event, so we pin the structural fact: the id the message carries is a real UUID
    # string, and the string "None" does not stand in for it. A blanked key interpolates None -> the
    # message contains "None" and no 36-char uuid.
    if message:
        # repr of the event_id appears in the f-string ({...!r}); a real id is a quoted uuid string, so
        # the message contains a single-quoted 36-char token. When the id key is blanked, event.get("")
        # is None and the f-string renders the bareword None (no quotes). Pin both directions.
        if "None" in message and "'" not in message:
            bad.append(
                "the append_failed Fault message must interpolate the event's real event_id, not None "
                f"(the 'event_id' key must be read): {message!r}"
            )
        # A real UUID v7 event_id has the canonical 8-4-4-4-12 hex shape; the message interpolates its
        # repr, so a quoted uuid-shaped token appears. A blanked 'event_id' key yields None, which has no
        # such token, so this fails under that mutant.
        uuid_re = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
        if re.search(uuid_re, message) is None:
            bad.append(
                "the append_failed Fault message must carry the event's own event_id (a UUID), proving "
                f"the 'event_id' key was read, not blanked to None: {message!r}"
            )

    # Detail equals {"detail": <known insert error>} EXACTLY: kills the "detail" dict key blanked to ""
    # (which makes detail {"": "insert blocked"} -- same value, wrong key -> key-equality fails) and kills
    # a stub returning {}.
    expected_detail = {"detail": _INSERT_ERROR}
    if out.get("detail") != expected_detail:
        bad.append(
            f"the append_failed Fault detail must equal {expected_detail!r} exactly (key 'detail' "
            f"carrying the insert error string): {out.get('detail')!r}"
        )
    return bad


_LAWS = {
    "append_fault_message_and_detail": _law_append_fault_message_and_detail,
}


def probe_append_fault():
    """The transaction-path failure Fault, built on a failed WriteOutcome, carries code append_failed, a
    message that names the transactional-insert failure and interpolates the event's own event_id, and a
    detail dict {"detail": <the insert error string>}."""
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
    bad = probe_append_fault()
    for msg in bad:
        print(f"FAIL HO-law [append_fault]: {msg}")
    print(f"append_fault laws: {len(_LAWS) - (1 if bad else 0)}/{len(_LAWS)} law-groups clean, {len(bad)} failures total")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(run())
