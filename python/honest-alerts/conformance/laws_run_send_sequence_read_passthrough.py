# scenario: run_send carries the honest-observe sequence_read marker through append_failed detail
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send carries the honest-observe sequence_read marker through append_failed detail
"""Red test for the run_send sequence-read pass-through clause (honest-alerts.hd run_send note).

THE CLAUSE UNDER TEST (run_send note, section 6b; append_in_transaction note, section 3.3):

  "When the append_in_transaction seam returns an honest-observe Fault, run_send invokes rollback_send
   and returns a Fault built via alerts_fault with code append_failed (category server); it carries
   honest-observe's own code and detail through into its own detail -- detail.observe is the append
   Fault's code and detail.observe_detail is the append Fault's detail (including the sequence_read
   stage marker when the event-log sequence read is the cause) -- so the read-stage cause is not lost
   at the seam."

This is the DISTINCT seam the ordinary append_failed probe (laws_run_send / laws_run_send_append_failed)
does NOT cover: those force an INSERT-stage abort (a BEFORE INSERT trigger) and pin only the code,
category, message_id and rollback. This probe forces the READ-stage failure instead -- the one
honest-observe's next_sequence catches and returns as a SequenceReadFailed whose observe_fault carries
detail.stage == "sequence_read" (honest-observe section 3.2/3.3) -- and pins the two pass-through keys
run_send must add so that read-stage cause survives the alerts/observe seam.

THE REAL DB, THE REAL honest-observe. conn is a real in-memory sqlite PEP-249 connection built from the
modules' own declared manifests exactly as laws_run_send builds it (the alerts-owned tables plus the
honest_event_log). The ONLY difference: the honest_event_log table is DROPPED before the call, so when
honest-observe's next_sequence runs its `SELECT ... FROM honest_event_log` inside run_send's open
transaction it hits a real OperationalError ("no such table: honest_event_log") and honest-observe
itself -- no mock of our code -- returns its own append_failed Observe Fault carrying
detail == {"stage": "sequence_read", "detail": "no such table: honest_event_log"}. That real Observe
Fault is what append_in_transaction returns by value, and what run_send must thread through.

THE LITERAL ORACLE (not vacuous, not circular). honest-observe's real sequence-read Observe Fault is
observed once, directly, by calling honest-observe's own run_append_in_transaction against the same
table-less connection shape (a direct observation of the dependency's contract, NOT a recomputation of
run_send). From it the probe reads the two literal, non-trivial values run_send must pass through:
  * the observe code  -> run_send's detail["observe"]        must equal it
  * the observe detail -> run_send's detail["observe_detail"] must equal it
and INDEPENDENTLY the probe pins the literal string "sequence_read" that must still appear as the stage
marker inside detail["observe_detail"], so the read-stage cause is provably not lost at the seam. A
stub run_send returning {} or a Fault with detail={"message_id": id} (exactly what main returns today)
fails every one of these, so the probe is not vacuous.

THE ROLLBACK is observed against the committed rows on the real conn -- SELECT counts off present,
queryable tables -- never inferred: alert_deliveries must have ZERO rows and the transaction must be
closed. (honest_event_log is absent on this path, so its emptiness is the drop itself, not a count.)

The .hd signature is run_send(message_type, recipient, payload, opts, context, conn), awaited.
"""

import asyncio
import sqlite3

import honest_observe as HO

from honest_alerts import run_send
from honest_type import is_fault
from laws_run_send import _GIVEN, _base_conn, _delivery_rows


def _observe_sequence_read_fault():
    """Observe honest-observe's OWN sequence-read Observe Fault once, directly, against a table-less
    connection -- a direct reading of the dependency's frozen contract (section 3.2/3.3), never a
    recomputation of run_send. Returns the (code, detail) honest-observe emits when its next_sequence
    read fails, which is exactly what run_send must thread into detail["observe"] / ["observe_detail"]."""
    probe = sqlite3.connect(":memory:")  # no honest_event_log table at all -> the SELECT raises
    try:
        fault = asyncio.run(HO.run_append_in_transaction(
            "alert.sent", "alert", "agg-observe", {"x": 1},
            {"auth": {}, "meta": {}}, "v1", probe,
        ))
    finally:
        probe.close()
    return fault.get("code"), fault.get("detail")


def _conn_sequence_read_blocked():
    """The read-stage-failure path: the full four-table conn laws_run_send builds, then the event-log
    table DROPPED. The alerts tables are seeded and writable (so the delivery rows get written first,
    inside run_send's open transaction), but honest-observe's next_sequence SELECT against the now-absent
    honest_event_log raises -- the read-stage failure honest-observe returns a SequenceReadFailed for,
    before any event is built or any insert attempted. run_send must roll the delivery rows back."""
    conn = _base_conn()
    table = HO.event_log_schema()["table"]
    conn.execute(f"DROP TABLE {table}")
    conn.commit()
    return conn


def probe_run_send_sequence_read_passthrough():
    """run_send surfaces a seam Observe Fault whose cause is a read-stage failure as its own server
    append_failed Fault that CARRIES honest-observe's own code (detail["observe"]) and detail
    (detail["observe_detail"]) through unchanged, so the honest-observe "sequence_read" stage marker
    still names the read-stage cause after the alerts/observe seam; and it rolls the delivery rows back
    on the one conn, leaving no committed row and a closed transaction."""
    bad = []

    observe_code, observe_detail = _observe_sequence_read_fault()

    # Guard the oracle itself: honest-observe must really be returning a sequence_read-marked Observe
    # Fault here, or there is nothing for run_send to pass through and this probe would be hollow.
    if not isinstance(observe_detail, dict) or observe_detail.get("stage") != "sequence_read":
        bad.append(
            f"PRECONDITION: honest-observe's run_append_in_transaction against a table-less conn must "
            f"return a sequence_read-marked Observe Fault; got code={observe_code!r} detail={observe_detail!r}"
        )
        return bad

    conn = _conn_sequence_read_blocked()
    try:
        result = asyncio.run(run_send(**_GIVEN, conn=conn))
        deliveries = _delivery_rows(conn)
        in_transaction = conn.in_transaction
    finally:
        conn.close()

    if not is_fault(result) or result.get("code") != "append_failed" or result.get("category") != "server":
        bad.append(
            f"run_send on a sequence-read failure -> {result!r}; expected an append_failed server Fault"
        )
        return bad

    detail = result.get("detail")
    if not isinstance(detail, dict):
        bad.append(f"append_failed detail must be a record, got {detail!r}")
        return bad

    if detail.get("observe") != observe_code:
        bad.append(
            f"append_failed detail['observe'] -> {detail.get('observe')!r}, expected honest-observe's "
            f"own code {observe_code!r} carried through the seam"
        )

    passed_detail = detail.get("observe_detail")
    if passed_detail != observe_detail:
        bad.append(
            f"append_failed detail['observe_detail'] -> {passed_detail!r}, expected honest-observe's own "
            f"detail {observe_detail!r} carried through the seam unchanged"
        )

    # Independent of the oracle equality above: the read-stage cause must still be nameable after the
    # seam -- the literal "sequence_read" stage marker must survive into observe_detail.
    if not (isinstance(passed_detail, dict) and passed_detail.get("stage") == "sequence_read"):
        bad.append(
            f"append_failed detail['observe_detail'] must still carry the 'sequence_read' stage marker so "
            f"the read-stage cause is not lost at the seam, got {passed_detail!r}"
        )

    if deliveries != ("rows", 0) or in_transaction:
        bad.append(
            f"sequence-read failure left deliveries={deliveries!r}, open transaction={in_transaction!r}; "
            f"expected an empty, closed, rolled-back transaction"
        )

    return bad


if __name__ == "__main__":
    failures = probe_run_send_sequence_read_passthrough()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
