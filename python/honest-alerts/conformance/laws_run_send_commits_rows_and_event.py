# scenario: run_send commits the delivery rows and the alert.sent event together on success
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send commits the delivery rows and the alert.sent event together on success
"""Red test for the run_send scenario of honest-alerts (specs/features/honest-alerts.feature):
"run_send commits the delivery rows and the alert.sent event together on success".

The scenario fixes the clean/success path of the one-transaction rule around the NEW terminus
seams (commit_send / is_failed_arm) the current main (ff31593) does not yet carry:

  Given ... a valid send with a matching route
  And conn ... where every delivery row writes clean, the alert.sent append writes clean, and the
      commit succeeds
  Then write_delivery returns a DeliveryWriteOk for each delivery (is_delivery_write_failed false),
      the append_in_transaction seam returns an Event and not a Fault, and commit_send returns a
      CommitOk (is_failed_arm false)
  And it returns a SendResult carrying the count of delivery rows written
  And after the single commit the delivery rows and the alert.sent event are both present, having
      landed together in the one owned transaction

THE REAL DB. conn is a standard DB-API connection (PEP 249) shared by the alerts-owned tables and
the honest-observe event log (honest-alerts.hd run_send note, sections 6.1 / 10b). This probe drives
the REAL run_send against a REAL in-memory sqlite connection -- never a mock of our own code. The
four tables (three alerts tables from honest_alerts.alert_tables_schema(), the event log from
honest_observe.event_log_schema()) are CREATEd from the modules' own declared manifests and the
matching registered type and route are seeded, all reusing the shared honest-alerts conformance
harness in laws_run_send.py so this probe never hardcodes the coder's columns and never duplicates
the real-DB build. All four tables live on the one conn, as the one-transaction rule requires.

WHY IT IS A REAL ATOMIC COMMIT, NOT A WRITE-IN-FLIGHT. The probe commits NOTHING itself after
run_send returns. The persistence it asserts can only have come from run_send's own single commit
(commit_send). To pin that the commit actually happened -- not that the rows merely sit in an open
transaction run_send left dangling -- the probe asserts conn.in_transaction is False after the call
(the one owned transaction was closed by the commit) AND then reads the delivery rows and the
alert.sent row back off the same conn. The sqlite autocommit flag flips to False while a write
transaction is open and back to True only once that transaction is committed (or rolled back); an
implementation that wrote the rows but never ran commit_send would leave in_transaction True and fail
here, so the probe distinguishes a committed send from an uncommitted one.

NON-VACUOUS. The clean path pins literal non-trivial outputs: run_send must return a NON-Fault
SendResult whose delivered count is exactly 1 (the one seeded route-and-channel produces one
Delivery), the committed alert_deliveries table must hold exactly 1 row, and honest_event_log must
hold exactly 1 alert.sent row for this message. A stub that returns [] / an empty result / a Fault,
or one that writes rows without committing, fails every one of these literal assertions.

A Fault is recognized by the reserved is_err tag read directly off the returned record (honest-type
section 13.2) -- nothing is recomputed from run_send, so there is no circular oracle. The .hd
signature is run_send(message_type, recipient, payload, opts, context, conn), awaited, returning
SendResult | Fault, SendResult being { delivered: int } (honest-alerts.hd line 165).
"""

import asyncio
import importlib

import honest_observe as HO

from honest_alerts import run_send

# Reuse the shared honest-alerts conformance harness: the real-DB build (four tables from the
# declared manifests on one conn, the matching registered type and route seeded), the valid send
# input, the honest committed-state readers, and the Fault / field accessors. No mock of our own
# code; a REAL in-memory sqlite connection built exactly as the module's own laws build theirs.
from laws_run_send import (
    _GIVEN,
    _alert_sent_rows,
    _conn_clean,
    _delivery_rows,
    _field,
    _is_fault,
)


# ---------------------------------------------------------------------------------------------------
# One case: the clean success path. Stated in full -- the valid send input (_GIVEN), the clean conn
# (_conn_clean: nothing blocks the append, the commit succeeds), and the atomic outcome its run must
# produce: a SendResult with delivered 1, one committed delivery row, one committed alert.sent row,
# and a closed transaction proving the single commit ran. There is no absence row here because the
# scenario fixes only the success path; the failure/rollback paths are their own scenarios and
# probes (laws_run_send_append_failed.py and the delivery_write_failed / commit_failed fragments).
# ---------------------------------------------------------------------------------------------------

_CASE = {
    "name": "clean-success-commits-rows-and-alert_sent-together",
    "expect_delivered": 1,
    "expect_delivery_rows": 1,
    "expect_alert_sent_rows": 1,
}


def _resolve(name):
    """Resolve one honest-alerts function by name, reading it off the installed package (importing the
    module fresh so the probe sees exactly what the module exports). Returns the callable or NOTHING
    (None) when the module does not declare it -- an absent seam is a failed assertion the scenario's
    first Then clause fixes (commit_send returning a CommitOk, is_failed_arm false), never silently
    skipped."""
    module = importlib.import_module("honest_alerts")
    return getattr(module, name, None)


def _check_commit_terminus(bad, conn):
    """The scenario's first Then clause, exercised on a real clean conn: commit_send is a terminus that
    commits the one owned transaction and returns a CommitOk, which the pure recognizer is_failed_arm
    reports as the non-failure arm (false). Both are honest-alerts seams the one-transaction redesign
    introduces; on a module that lacks them this clause cannot hold. The commit itself is real (a row
    is written then commit_send is asked to commit it on the real conn), so a stub cannot pass."""
    commit_send = _resolve("commit_send")
    is_failed_arm = _resolve("is_failed_arm")
    if commit_send is None:
        bad.append(
            "honest_alerts exposes no commit_send: the scenario fixes a single owned commit through "
            "the commit_send terminus that returns a CommitOk, the peer of write_delivery and "
            "rollback_send"
        )
    if is_failed_arm is None:
        bad.append(
            "honest_alerts exposes no is_failed_arm: the scenario branches the clean commit via the "
            "pure recognizer is_failed_arm returning false on a CommitOk"
        )
    if commit_send is None or is_failed_arm is None:
        return
    # Write one real row in an open transaction, then let commit_send commit it on the real conn.
    conn.execute("CREATE TABLE IF NOT EXISTS _commit_probe (v TEXT)")
    conn.execute("INSERT INTO _commit_probe (v) VALUES ('x')")
    outcome = asyncio.run(commit_send(conn))
    if _is_commit_ok(outcome) is not True:
        bad.append(
            f"commit_send(conn) on a clean commit -> {outcome!r}, expected a CommitOk with ok true "
            f"(the success arm of the one owned commit)"
        )
    if is_failed_arm(outcome) is not False:
        bad.append(
            f"is_failed_arm(CommitOk) -> {is_failed_arm(outcome)!r}, expected False: a clean "
            f"commit is the non-failure arm"
        )
    if conn.in_transaction:
        bad.append("commit_send did not close the transaction it was asked to commit")


def _is_commit_ok(value):
    """True when value is the CommitOk success arm (honest-alerts.hd type CommitOk = { ok: bool }),
    read directly off the record -- nothing recomputed from commit_send, so no circular oracle."""
    if isinstance(value, dict):
        return value.get("ok") is True
    return getattr(value, "ok", None) is True


def _run(given, conn):
    """Call the real run_send once, awaiting it (the .hd marks run_send awaited). Returns ('value', v)
    or ('raised', e); a raise breaks the never-raises bare-union contract the scenario pins."""
    try:
        return ("value", asyncio.run(run_send(
            given["message_type"],
            given["recipient"],
            given["payload"],
            given["opts"],
            given["context"],
            conn,
        )))
    except Exception as exc:  # run_send must return by the union arm, never raise
        return ("raised", exc)


def _assert_committed(bad, label, reader, conn, expected):
    """Assert a committed-row count honestly: a query error is surfaced as a failed assertion, never
    collapsed into a success-looking count."""
    outcome, detail = reader(conn)
    if outcome == "query_error":
        bad.append(
            f"run_send({_CASE['name']}) could not read {label} to assert the committed state: "
            f"{type(detail).__name__}: {detail}. An unreadable table is a failed assertion, never "
            f"evidence about the commit"
        )
    elif detail != expected:
        bad.append(
            f"run_send({_CASE['name']}) committed {detail} {label} row(s), expected {expected}: on "
            f"the clean path the delivery rows and the alert.sent event land together in the one "
            f"owned transaction"
        )


def probe_run_send_commits_rows_and_event():
    """On the clean success path run_send writes each delivery clean, appends alert.sent clean, and
    commits the one owned transaction once (commit_send -> CommitOk): it returns a SendResult carrying
    the count of delivery rows written, and after that single commit both the delivery rows and the
    alert.sent event are present on the one conn, having landed together. The commit is proven, not
    assumed -- run_send closed its own transaction (conn.in_transaction False), the probe committed
    nothing itself, and the rows read back off the same conn."""
    bad = []

    # Clause one: the commit terminus the scenario names, exercised on its own real clean conn so the
    # commit is genuinely performed and observed, not inferred from run_send's return.
    terminus_conn = _conn_clean()
    try:
        _check_commit_terminus(bad, terminus_conn)
    finally:
        terminus_conn.close()

    conn = _conn_clean()
    try:
        kind, result = _run(_GIVEN, conn)

        if kind == "raised":
            bad.append(
                f"run_send({_CASE['name']}) raised {type(result).__name__}: {result}; the clean path "
                f"must return a SendResult by the union arm, never raise"
            )
            return bad

        if _is_fault(result):
            bad.append(
                f"run_send({_CASE['name']}) -> Fault {result!r}; expected a SendResult: a send whose "
                f"deliveries write clean, whose alert.sent append writes clean and whose commit "
                f"succeeds is a success, not a fault"
            )
        else:
            delivered = _field(result, "delivered")
            if delivered != _CASE["expect_delivered"]:
                bad.append(
                    f"run_send({_CASE['name']}) SendResult.delivered -> {delivered!r}, expected "
                    f"{_CASE['expect_delivered']!r} (the one seeded route-and-channel produces one "
                    f"Delivery, so the count of delivery rows written is 1)"
                )

        # The single commit must have closed the one owned transaction. The probe committed nothing;
        # a run_send that wrote the rows but never ran commit_send would leave this True and the
        # committed-row reads below would not see a durable commit. sqlite flips in_transaction back to
        # False only once the open write transaction is committed (or rolled back).
        if conn.in_transaction:
            bad.append(
                f"run_send({_CASE['name']}) left the transaction open (conn.in_transaction True): the "
                f"clean path must run the single commit_send so the delivery rows and the alert.sent "
                f"event are durably committed, not left in flight"
            )

        # After that single commit, both are present -- read back off the same conn, the probe having
        # committed nothing of its own.
        _assert_committed(bad, "alert_deliveries", _delivery_rows, conn, _CASE["expect_delivery_rows"])
        _assert_committed(bad, "alert.sent", _alert_sent_rows, conn, _CASE["expect_alert_sent_rows"])

        # And the alert.sent event folds under the message's own aggregate id, so the committed event
        # is the one about this send (the mailbox read-path source of truth), not an unrelated row.
        event_log = HO.event_log_schema()["table"]
        try:
            rows = conn.execute(
                f"SELECT aggregate_type, aggregate_id FROM {event_log} WHERE event_type = ?",
                ("alert.sent",),
            ).fetchall()
        except Exception as exc:
            bad.append(f"run_send({_CASE['name']}) could not read the committed alert.sent event: {exc}")
        else:
            for aggregate_type, aggregate_id in rows:
                if aggregate_type != "alert":
                    bad.append(
                        f"committed alert.sent event aggregate_type -> {aggregate_type!r}, expected "
                        f"'alert' (every event about one message folds under the alert aggregate)"
                    )
                if not aggregate_id:
                    bad.append("committed alert.sent event carries no aggregate_id (the message id)")
    finally:
        conn.close()
    return bad


if __name__ == "__main__":
    failures = probe_run_send_commits_rows_and_event()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
