# scenario: run_send never produces a split state between the delivery rows and the alert.sent event
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send never produces a split state between the delivery rows and the alert.sent event
"""Red test for the run_send scenario "run_send never produces a split state between the delivery
rows and the alert.sent event" (specs/features/honest-alerts.feature line 144).

THE PROPERTY. The scenario's three Then clauses, pinned as one atomicity invariant observed on the
one real connection run_send owns:

  (line 148) "there is no path where the delivery rows commit without the alert.sent event or the
   alert.sent event commits without the delivery rows"
  (line 149) "the single commit_send is the only commit, so the delivery rows and the alert.sent
   append land together or not at all"
  (line 150) "every pre-commit failure (a DeliveryWriteFailed from write_delivery or an
   honest-observe Fault from the append_in_transaction seam) rolls back through rollback_send,
   leaving nothing partial committed"

Encoded as the no-split invariant over the real committed state: after run_send returns, the count of
committed delivery rows and the count of committed alert.sent events must be EITHER both present
(the clean path, where the single commit_send commits them together) OR both absent (every failure
path, rolled back together). One present without the other is a split state and a failed assertion.
There is no path -- clean, append-faults, or delivery-write-faults -- on which the two counts
disagree about having committed.

THE FAILURE POINTS ARE DATA. Three cases enumerate the paths named in the scenario:
  * clean                 -- nothing blocks either write; both must commit (1 delivery, 1 alert.sent).
  * append-faults         -- the alert.sent append aborts at the real boundary (the seam returns /
                             behaves as an honest-observe Fault); run_send must roll back, leaving
                             NEITHER the delivery rows NOR the alert.sent event committed.
  * delivery-write-faults -- the delivery-row insert aborts at the real boundary (a DeliveryWriteFailed
                             from write_delivery); run_send must roll back, leaving NEITHER committed
                             and never reaching or committing the alert.sent append.

THE REAL DB, NO MOCKS OF OUR CODE. The harness is the one laws_run_send.py already builds against a
real in-memory sqlite connection carrying the four tables (the three alerts tables from
alert_tables_schema() plus honest_event_log from honest-observe's event_log_schema()) on one conn,
seeded with the matching registered type and route from the modules' own declared manifests. We reuse
its builders and readers so the seed cannot drift from the schema; the only thing this probe adds is
the third failure point, a real BEFORE INSERT trigger on alert_deliveries, built the same way
laws_run_send.py blocks the event log.

NOT VACUOUS, NOT CIRCULAR. The clean case pins the literal non-trivial committed state (exactly 1
delivery row AND 1 alert.sent event). The two failure cases pin the literal absence (0 and 0 on both
tables). The expected values are read straight off the real committed rows with SELECT count(*); the
Fault arm is recognized by the reserved is_err tag read directly off the returned value. Nothing is
recomputed from run_send, so the two sides never move together. A read that errors is surfaced as a
failed assertion through laws_run_send.py's two-arm readers, never collapsed into a success-looking 0.

THE SPLIT-STATE CHECK IS EXPLICIT. For every case the probe asserts not just the two counts
individually but that they AGREE: delivery-present-iff-alert-present. A path that committed the
delivery rows but rolled back the alert.sent event (or the reverse) fails on the agreement check by
name, which is the exact defect this scenario forbids and the exact defect the current emit-based
run_send exhibits (write_delivery commits each row on its own, so a later failed append leaves the
rows committed without the event).

The .hd signature is run_send(message_type, recipient, payload, opts, context, conn), awaited.
"""

import asyncio

import honest_observe as HO

from honest_alerts import run_send
from tx_harness import connect, database

# Reuse the real-DB harness laws_run_send.py already builds: the seeded four-table conn, the builders
# that create tables from the declared manifests, the two-arm committed-state readers, and the shared
# _GIVEN send input. Never a mock of our own code -- this is the real connection run_send writes on.
from laws_run_send import (
    _GIVEN,
    _alert_sent_rows,
    _base_conn,
    _conn_append_blocked,
    _conn_clean,
    _delivery_rows,
    _table_manifest,
)


def _conn_delivery_blocked():
    """The delivery-write-faults path: a real BEFORE INSERT trigger on alert_deliveries ABORTs every
    insert into it, so write_delivery reports a DeliveryWriteFailed at its own boundary. The table is
    present and fully queryable (so the committed count is observable), but no delivery row can land.
    run_send must roll back through rollback_send and never reach or commit the alert.sent append, so
    NEITHER the delivery rows NOR the alert.sent event is committed -- the two share one fate."""
    conn = _base_conn()
    table = _table_manifest("alert_deliveries")["table"]
    conn.execute(
        f"CREATE TRIGGER block_delivery_insert BEFORE INSERT ON {table} "
        f"BEGIN SELECT RAISE(ABORT, 'delivery-row write blocked'); END"
    )
    conn.commit()
    return conn


def _conn_commit_blocked():
    """A deferred foreign key violation raised by the alert.sent insert makes COMMIT itself fail."""
    uri, keeper = database("commit")
    conn = connect(uri, {})
    keeper.close()
    return conn


def _is_fault(value):
    """True when value is the Fault arm: a record carrying the reserved is_err tag set true
    (honest-alerts.hd type Fault; honest-type section 13.2), read directly off the value."""
    if isinstance(value, dict):
        return value.get("is_err") is True
    return getattr(value, "is_err", None) is True


# The failure points are data. Each row is one path named in the scenario, carrying the connection
# builder that creates that path on a real conn and the committed state that path must leave: the two
# counts, and whether the two should both be present or both absent. No path leaves them disagreeing.
_CASES = [
    {
        "name": "clean-path-both-commit-together",
        "conn": _conn_clean,
        # The single commit_send commits the delivery rows and the alert.sent append together.
        "expect_delivery_rows": 1,
        "expect_alert_sent_rows": 1,
        "expect_fault": False,
    },
    {
        "name": "append-faults-both-roll-back-together",
        "conn": _conn_append_blocked,
        # A pre-commit failure from the append_in_transaction seam: rollback_send discards BOTH the
        # delivery rows and the (never-appended) alert.sent event. Nothing partial is committed.
        "expect_delivery_rows": 0,
        "expect_alert_sent_rows": 0,
        "expect_fault": True,
    },
    {
        "name": "delivery-write-faults-both-roll-back-together",
        "conn": _conn_delivery_blocked,
        # A pre-commit DeliveryWriteFailed from write_delivery: rollback_send discards the attempted
        # delivery rows and run_send never appends or commits alert.sent. Both absent.
        "expect_delivery_rows": 0,
        "expect_alert_sent_rows": 0,
        "expect_fault": True,
    },
    {
        "name": "commit-faults-both-roll-back-together",
        "conn": _conn_commit_blocked,
        # sqlite refuses the COMMIT with the transaction open; run_send rolls it back.
        "expect_delivery_rows": 0,
        "expect_alert_sent_rows": 0,
        "expect_fault": True,
    },
]


def _run(conn):
    """Call the real run_send once, awaiting it (the .hd marks run_send awaited). Returns ('value', v)
    or ('raised', e); a raise breaks the never-raises bare-union contract and is itself a failure."""
    try:
        return ("value", asyncio.run(run_send(
            _GIVEN["message_type"],
            _GIVEN["recipient"],
            _GIVEN["payload"],
            _GIVEN["opts"],
            _GIVEN["context"],
            conn,
        )))
    except Exception as exc:  # run_send must return by arm, never raise
        return ("raised", exc)


def _count(bad, case, label, reader, conn):
    """Read one committed count honestly through laws_run_send.py's two-arm reader. A query error is
    surfaced as a failed assertion for this case and returned as None, never collapsed into 0 -- an
    unreadable table is never read as a rolled-back write."""
    outcome, detail = reader(conn)
    if outcome == "query_error":
        bad.append(
            f"run_send({case['name']}) could not read {label} to judge the no-split invariant: "
            f"{type(detail).__name__}: {detail}. An unreadable table is a failed assertion, never "
            f"evidence of zero committed rows"
        )
        return None
    return int(detail)


def probe_run_send_no_split_state():
    """run_send never produces a split state: the only commit is the single commit_send on the clean
    path, and every pre-commit failure (a DeliveryWriteFailed from write_delivery or an honest-observe
    Fault from the append_in_transaction seam) rolls back through rollback_send, so across the clean
    path and every failure path the committed delivery rows and the committed alert.sent event share
    one fate -- both present or both absent, never one without the other."""
    bad = []
    for case in _CASES:
        conn = case["conn"]()
        kind, result = _run(conn)

        if kind == "raised":
            bad.append(
                f"run_send({case['name']}) raised {type(result).__name__}: {result}; a rolled-back "
                f"transaction is a returned Fault arm, never a raise"
            )
            conn.close()
            continue

        # The returned arm must match the path: a SendResult on the clean path, a Fault on every
        # pre-commit failure path (the failure is surfaced by return, never swallowed).
        if case["expect_fault"] and not _is_fault(result):
            bad.append(
                f"run_send({case['name']}) -> {result!r}; expected a Fault arm (is_err true): a "
                f"pre-commit failure must be surfaced by return so the caller sees the rollback"
            )
        if not case["expect_fault"] and _is_fault(result):
            bad.append(
                f"run_send({case['name']}) -> Fault {result!r}; expected a SendResult: the clean path "
                f"commits both through the single commit_send"
            )

        deliveries = _count(bad, case, "alert_deliveries", _delivery_rows, conn)
        sent = _count(bad, case, "alert.sent", _alert_sent_rows, conn)

        # The two individual counts must match the path's expected committed state.
        if deliveries is not None and deliveries != case["expect_delivery_rows"]:
            bad.append(
                f"run_send({case['name']}) committed {deliveries} delivery row(s), expected "
                f"{case['expect_delivery_rows']}"
            )
        if sent is not None and sent != case["expect_alert_sent_rows"]:
            bad.append(
                f"run_send({case['name']}) committed {sent} alert.sent event(s), expected "
                f"{case['expect_alert_sent_rows']}"
            )

        # The no-split invariant, asserted directly: the delivery rows are committed if and only if
        # the alert.sent event is committed. One present without the other is the split state this
        # scenario forbids, whichever side committed alone.
        if deliveries is not None and sent is not None:
            delivery_present = deliveries > 0
            alert_present = sent > 0
            if delivery_present != alert_present:
                committed = "delivery rows" if delivery_present else "the alert.sent event"
                rolled_back = "the alert.sent event" if delivery_present else "the delivery rows"
                bad.append(
                    f"run_send({case['name']}) left a SPLIT STATE: {committed} committed "
                    f"({deliveries} delivery, {sent} alert.sent) while {rolled_back} did not. The "
                    f"delivery rows and the alert.sent event must share one fate -- the single "
                    f"commit_send is the only commit and every pre-commit failure rolls back through "
                    f"rollback_send, so there is no path where one commits without the other"
                )

        if conn.in_transaction:
            bad.append(f"run_send({case['name']}) left a transaction open")
        conn.close()
    return bad


if __name__ == "__main__":
    failures = probe_run_send_no_split_state()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
