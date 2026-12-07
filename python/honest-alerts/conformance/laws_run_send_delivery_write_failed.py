# scenario: run_send rolls back and returns delivery_write_failed when a delivery row write fails
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send rolls back and returns delivery_write_failed when a delivery row write fails
"""Red test for the run_send scenario of honest-alerts (specs/features/honest-alerts.feature):
"a failed delivery-row write appends no event and rolls back".

The clauses under test are the delivery-write-failure arm of run_send's one-transaction contract
(honest-alerts.hd run_send note, section 6b):

  "It writes each Delivery in the plan through write_delivery on that conn, which reports
   DeliveryWriteOk | DeliveryWriteFailed by value and never raises; run_send branches each write via
   the pure recognizer is_delivery_write_failed. On a DeliveryWriteFailed it invokes rollback_send,
   appends nothing, and returns a Fault built via alerts_fault with code delivery_write_failed
   (category server, section 6b) whose detail.detail carries the writer reason, so nothing is committed."

and the write_delivery note it leans on:

  "It catches the database error at its own boundary and NEVER raises: ... on a refused or failed
   insert it returns a DeliveryWriteFailed carrying the database error string in detail."

THE REAL DB. conn is a standard DB-API connection (PEP 249) shared by the alerts-owned tables and the
honest-observe event log. This probe drives the REAL run_send against the REAL in-memory sqlite harness
the run_send laws already build (_base_conn in laws_run_send.py): the four tables CREATEd from the
modules' own declared manifests on one conn, seeded with the registered type and the matching route so
run_send reaches the write path. No mock of our own code is used anywhere.

HOW THE DELIVERY WRITE IS MADE TO FAIL, the honest way. A real BEFORE INSERT trigger on the
alert_deliveries table ABORTs every insert into it -- exactly the idiom the sibling append-failure law
uses on honest_event_log (_conn_append_blocked). The alert_deliveries table stays PRESENT and fully
queryable, so the committed state (zero delivery rows) is honestly observable; only the insert is
refused. write_delivery must catch that database error at its own boundary and return a
DeliveryWriteFailed by value, never raise -- so run_send's is_delivery_write_failed branch fires,
rolls back, appends nothing, and returns the delivery_write_failed Fault.

THE ASSERTIONS are made directly against the committed rows on the real conn -- SELECT counts, not the
returned value -- so the rolled-back fate is observed, not inferred:
  * run_send returns a Fault whose code is "delivery_write_failed" and category is "server" (the literal
    non-trivial values the .hd note / section 6b fix; read off the returned record by the reserved
    is_err tag, nothing recomputed, so there is no circular oracle);
  * NO alert.sent row was appended to the event log (the append step never ran); and
  * NO delivery row remains (the transaction rolled back).

A failed query is never read as a success-looking 0: the committed-state readers return a two-arm
outcome, ("rows", n) when the table was read and ("query_error", exc) when it was not, reused from
laws_run_send; both tables are present and queryable on this path (only the delivery insert is blocked),
so both counts are honestly observable, and a read error is surfaced as a failed assertion.

The .hd signature is run_send(message_type, recipient, payload, opts, context, conn), awaited.
"""

import asyncio

import honest_observe as HO

from honest_alerts import run_send
from honest_type import is_fault
from laws_run_send import _GIVEN, _alert_sent_rows, _base_conn, _delivery_rows, _table_manifest


# ---------------------------------------------------------------------------------------------------
# The failed-delivery-write path: a real BEFORE INSERT trigger on alert_deliveries ABORTs every insert
# into it. The table is present and fully queryable (so the committed state is observable), but the
# first delivery-row insert write_delivery performs cannot complete -- a refused insert write_delivery
# must catch at its own boundary and report as a DeliveryWriteFailed by value. Under the one-transaction
# rule run_send then rolls back (discarding anything partial) and appends no alert.sent.
# ---------------------------------------------------------------------------------------------------

def _conn_delivery_write_blocked():
    """The seeded four-table conn (laws_run_send._base_conn) with a real trigger that ABORTs every
    insert into alert_deliveries, so write_delivery's insert is refused at the database boundary."""
    conn = _base_conn()
    table = _table_manifest("alert_deliveries")["table"]
    conn.execute(
        f"CREATE TRIGGER block_delivery_insert BEFORE INSERT ON {table} "
        f"BEGIN SELECT RAISE(ABORT, 'delivery-row insert blocked'); END"
    )
    conn.commit()
    return conn


def _event_log_rows(conn):
    """The committed total rows in honest_event_log on this conn (every event type), so the assertion
    'appends no event' is observed over the whole log, not just alert.sent. Returns ("rows", n) when the
    table was read, ("query_error", exc) otherwise -- a failed read is a failed assertion, never zero."""
    table = HO.event_log_schema()["table"]
    try:
        row = conn.execute(f"SELECT count(*) FROM {table}").fetchone()
    except Exception as exc:  # a failed read is surfaced, never reported as 0 committed rows
        return ("query_error", exc)
    return ("rows", int(row[0]))


def _run(conn):
    """Call the real run_send once, awaiting it (the .hd marks run_send awaited). Returns ('value', v),
    or ('raised', e) if it raised -- a raise itself breaks the never-raises bare-union contract the
    scenario pins (write_delivery catches its own database error and reports by value)."""
    try:
        return ("value", asyncio.run(run_send(
            _GIVEN["message_type"],
            _GIVEN["recipient"],
            _GIVEN["payload"],
            _GIVEN["opts"],
            _GIVEN["context"],
            conn,
        )))
    except Exception as exc:  # run_send must not raise; a raise breaks the bare-union contract
        return ("raised", exc)


def probe_run_send_delivery_write_failed():
    """A failed delivery-row write appends no event and rolls back: with the first alert_deliveries
    insert refused at the real database boundary, run_send returns a delivery_write_failed server Fault,
    the event log carries no alert.sent (and no event at all), and no delivery row remains -- the one
    transaction rolled back. Observed on the real conn, not inferred from the returned value."""
    conn = _conn_delivery_write_blocked()
    try:
        kind, result = _run(conn)
        deliveries = _delivery_rows(conn)
        alert_sent = _alert_sent_rows(conn)
        events = _event_log_rows(conn)
        in_transaction = conn.in_transaction
    finally:
        conn.close()

    bad = []

    if kind == "raised":
        bad.append(
            f"run_send raised {type(result).__name__}: {result}; write_delivery must catch the refused "
            f"insert at its own boundary and report a DeliveryWriteFailed by value, and run_send must "
            f"return a delivery_write_failed Fault -- neither may raise"
        )
        return bad

    # The returned arm: a server Fault with the exact code section 6b / the run_send note fix.
    if not is_fault(result):
        bad.append(
            f"run_send returned {result!r}, expected a Fault; a refused delivery-row write is surfaced "
            f"as a delivery_write_failed Fault, never a SendResult"
        )
    else:
        code = result.get("code") if isinstance(result, dict) else getattr(result, "code", None)
        category = result.get("category") if isinstance(result, dict) else getattr(result, "category", None)
        if code != "delivery_write_failed" or category != "server":
            bad.append(
                f"run_send returned a Fault with code={code!r} category={category!r}, expected code "
                f"'delivery_write_failed' category 'server' (section 6b)"
            )
        # The message is part of the Fault value: it is a TWO-LINE operator string, so a non-empty check
        # alone is vacuous -- blanking either physical line leaves the other non-empty and passes. The
        # message (boundary.py 337-338) is the two lines:
        #   line 1: "a delivery-row write to alert_deliveries failed and the send was rolled back. ..."
        #   line 2: "Check the alert_deliveries table and the connection, then retry the send."
        # so each line is pinned by a phrase that appears ONLY on that line: blanking line 1 drops
        # "a delivery-row write to alert_deliveries failed", blanking line 2 drops "retry the send".
        message = result.get("message") if isinstance(result, dict) else getattr(result, "message", None)
        if not isinstance(message, str) or not message.strip():
            bad.append(
                f"run_send delivery_write_failed Fault message -> {message!r}; must be a non-empty "
                f"operator string, never blank"
            )
        else:
            if "a delivery-row write to alert_deliveries failed" not in message:
                bad.append(
                    f"run_send delivery_write_failed Fault message -> {message!r}; its first line must "
                    f"state the failure: 'a delivery-row write to alert_deliveries failed'"
                )
            if "retry the send" not in message:
                bad.append(
                    f"run_send delivery_write_failed Fault message -> {message!r}; its second line must "
                    f"give the operator action: 'retry the send'"
                )
        # The detail is part of the Fault value: detail.message_id must carry the generated (non-empty)
        # message id for the failed send, and detail.detail must carry the writer's reason string (the
        # refused-insert database error write_delivery surfaces), so neither the id nor the cause is lost
        # at the boundary. A builder that dropped either key, or swapped the keys, fails here.
        detail = result.get("detail") if isinstance(result, dict) else getattr(result, "detail", None)
        if not isinstance(detail, dict):
            bad.append(
                f"run_send delivery_write_failed Fault detail -> {detail!r}; must be a record carrying "
                f"message_id and detail"
            )
        else:
            message_id = detail.get("message_id")
            if not isinstance(message_id, str) or not message_id:
                bad.append(
                    f"delivery_write_failed detail.message_id -> {message_id!r}; must carry the generated "
                    f"message id (non-empty) for the failed send"
                )
            reason = detail.get("detail")
            if not isinstance(reason, str) or not reason.strip():
                bad.append(
                    f"delivery_write_failed detail.detail -> {reason!r}; must carry the writer's reason "
                    f"string (the refused-insert database error), non-empty, so the cause is not lost"
                )
            elif "delivery-row insert blocked" not in reason:
                bad.append(
                    f"delivery_write_failed detail.detail -> {reason!r}; must carry the refused-insert "
                    f"database error raised at the delivery boundary ('delivery-row insert blocked')"
                )

    # The append step never ran: no alert.sent row, and no event in the log at all.
    outcome, detail = alert_sent
    if outcome == "query_error":
        bad.append(
            f"could not read alert.sent rows to assert the append never ran: "
            f"{type(detail).__name__}: {detail}. An unreadable table is a failed assertion, never zero"
        )
    elif detail != 0:
        bad.append(
            f"a failed delivery write left {detail} alert.sent row(s), expected 0: on a DeliveryWriteFailed "
            f"run_send appends nothing"
        )

    outcome, detail = events
    if outcome == "query_error":
        bad.append(
            f"could not read the event log to assert no event was appended: "
            f"{type(detail).__name__}: {detail}. An unreadable table is a failed assertion, never zero"
        )
    elif detail != 0:
        bad.append(
            f"a failed delivery write left {detail} event(s) in the log, expected 0: the append step "
            f"never ran"
        )

    # The transaction rolled back: no delivery row remains, and the transaction is closed.
    outcome, detail = deliveries
    if outcome == "query_error":
        bad.append(
            f"could not read alert_deliveries to assert the rollback: "
            f"{type(detail).__name__}: {detail}. An unreadable table is a failed assertion, never zero"
        )
    elif detail != 0:
        bad.append(
            f"a failed delivery write left {detail} delivery row(s), expected 0: run_send rolls the "
            f"transaction back through rollback_send so nothing is committed"
        )

    if in_transaction:
        bad.append(
            "run_send left the transaction open after a failed delivery write; the rolled-back "
            "transaction must be closed"
        )

    return bad


if __name__ == "__main__":
    failures = probe_run_send_delivery_write_failed()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
