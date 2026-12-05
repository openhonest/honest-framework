# scenario: write_delivery returns DeliveryWriteFailed on a refused insert and never raises
"""Red test for the write_delivery failure-arm scenario of honest-alerts.

The scenario this probe fixes (specs/features/honest-alerts.feature::write_delivery, honest-alerts.hd
section 6.1, role boundary_out, awaited; types DeliveryWriteOk | DeliveryWriteFailed):

  "it catches the database error at its own boundary and never raises"
  "on a clean insert it returns a DeliveryWriteOk with ok true, and the writer leaves the commit to
   the send transaction, never committing"
  "on a refused or failed insert (for example an OperationalError from a missing alert_deliveries
   table, or an integrity refusal) it returns a DeliveryWriteFailed carrying the database error string
   in detail, and it neither commits nor rolls back, leaving run_send to roll back through rollback_send"

and the recognizer the scenario names (honest-alerts.hd is_failed_arm):

  "it is true when the value is a DeliveryWriteFailed (the failure arm's record shape, carrying detail)
   and false when it is the DeliveryWriteOk success arm"

THE REAL DB. conn is a PEP-249 connection. This probe drives the REAL write_delivery against a REAL
in-memory sqlite connection -- never a mock of our own code. The alert_deliveries table is CREATEd from
the module's OWN declared manifest (alert_tables_schema()) on the clean case, so the probe never
hardcodes the coder's columns. The failure is produced by a REAL BEFORE INSERT trigger that ABORTs
every insert into the present alert_deliveries table -- a genuine driver refusal at the boundary, the
kind of refused insert the scenario fixes, not a mock.

The two arms are recognized by the REAL pure recognizer is_failed_arm (honest-alerts),
exactly as run_send would branch them -- the arm is read, never recomputed, so there is no circular
oracle, and the DeliveryWriteFailed.detail string is pinned non-empty as a literal non-trivial fact.

THE CASES, as data:
  (a) CLEAN: a present, writable alert_deliveries table. write_delivery returns the DeliveryWriteOk
      arm (is_failed_arm False), the one pending row is written UNCOMMITTED (it is still in
      the caller's open transaction and a caller rollback discards it, proving write_delivery did not
      commit), and it does not raise.
  (b) REFUSED: a real BEFORE INSERT trigger ABORTs the insert. write_delivery CATCHES the driver error
      at its own boundary and returns the DeliveryWriteFailed arm (is_failed_arm True)
      carrying the driver error string in detail; NO raise escapes, and no row is written.

Why this is not vacuous: on current main write_delivery returns {"ok": True} with no failure arm and
lets the DB error raise, and is_failed_arm does not exist. Against that, the import fails
(RED), and even with the import satisfied a {"ok": True}-only stub cannot produce is_failed_arm
True on the refused case and lets the abort raise, so case (b) fails. A stub body that merely returns
some fixed DeliveryWriteFailed would fail case (a) (is_failed_arm must be False on a clean
insert and the row must be present). Both arms are pinned to distinct literal outcomes.

The .hd signature is write_delivery(delivery, conn), awaited; is_failed_arm(value) is pure.

Run directly:
  cd python && uv run --package honest-alerts \
    python honest-alerts/conformance/laws_write_delivery_failed.py
"""

import asyncio

from honest_alerts import is_failed_arm, write_delivery

from laws_write_delivery import _DELIVERY, _conn, _delivery_row, _table_manifest


def _run(delivery, conn):
    """Call the real write_delivery once, awaiting it (the .hd marks write_delivery awaited). Returns
    ('ok', value) or ('raised', exc). A raise is itself a failure: the scenario fixes that write_delivery
    catches the database error at its own boundary and never raises."""
    try:
        return ("ok", asyncio.run(write_delivery(delivery, conn)))
    except Exception as exc:
        return ("raised", exc)


def _conn_insert_blocked():
    """A real in-memory sqlite conn carrying a present alert_deliveries table (from the declared
    manifest) with a BEFORE INSERT trigger that ABORTs every insert -- a genuine driver refusal at the
    write boundary, the refused insert the scenario names. The table is present and queryable, so the
    zero-rows fact is honestly observable; only the insert is blocked."""
    conn = _conn()
    table = _table_manifest("alert_deliveries")["table"]
    conn.execute(
        f"CREATE TRIGGER block_delivery_insert BEFORE INSERT ON {table} "
        f"BEGIN SELECT RAISE(ABORT, 'delivery insert blocked'); END"
    )
    conn.commit()
    return conn


def probe_write_delivery_failed():
    """write_delivery returns DeliveryWriteOk (is_failed_arm False) on a clean insert, writing
    the one pending row uncommitted; on a refused insert it catches the driver error at its own boundary
    and returns DeliveryWriteFailed (is_failed_arm True) carrying the error string in detail,
    never raising and never committing. The arm is recognized by the real is_failed_arm; the
    committed state is read off the real conn, never inferred from the returned value."""
    bad = []

    # ----- case (a): clean insert -> DeliveryWriteOk, row written uncommitted, no raise -----
    conn = _conn()
    table = _table_manifest("alert_deliveries")["table"]
    kind, result = _run(_DELIVERY, conn)
    if kind == "raised":
        bad.append(
            f"write_delivery(clean) raised {type(result).__name__}: {result}; a present writable "
            f"alert_deliveries table is a clean insert, the boundary must return DeliveryWriteOk, not raise"
        )
    else:
        if is_failed_arm(result) is not False:
            bad.append(
                f"write_delivery(clean) -> is_failed_arm({result!r}) is "
                f"{is_failed_arm(result)!r}, expected False: a clean insert is the success arm"
            )
        outcome, detail = _delivery_row(conn, _DELIVERY["message_id"])
        if outcome == "query_error":
            bad.append(
                f"write_delivery(clean) left alert_deliveries unreadable: {type(detail).__name__}: "
                f"{detail}. An unreadable table is a failed assertion, never a missing write"
            )
        elif outcome == "none":
            bad.append(
                f"write_delivery(clean) wrote {detail} row(s) for message_id "
                f"{_DELIVERY['message_id']!r}, expected exactly 1: the boundary must write the pending row"
            )
        # The row must be UNCOMMITTED: write_delivery leaves the commit to the send transaction, so a
        # caller rollback discards it. If a row survives the rollback, write_delivery committed, which
        # the scenario forbids.
        conn.rollback()
        remaining = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        if remaining != 0:
            bad.append(
                f"write_delivery(clean) left {remaining} committed delivery row(s) after a caller "
                f"rollback, expected 0: the writer never commits, it leaves the commit to run_send"
            )
    conn.close()

    # ----- case (b): refused insert -> DeliveryWriteFailed carrying the driver error, no raise -----
    conn = _conn_insert_blocked()
    kind, result = _run(_DELIVERY, conn)
    if kind == "raised":
        bad.append(
            f"write_delivery(refused) raised {type(result).__name__}: {result}; the scenario fixes that "
            f"write_delivery catches the database error at its own boundary and never raises -- it must "
            f"return the DeliveryWriteFailed arm by value instead"
        )
    else:
        if is_failed_arm(result) is not True:
            bad.append(
                f"write_delivery(refused) -> is_failed_arm({result!r}) is "
                f"{is_failed_arm(result)!r}, expected True: a refused insert is the "
                f"DeliveryWriteFailed arm"
            )
        else:
            detail = result.get("detail") if isinstance(result, dict) else getattr(result, "detail", None)
            if not isinstance(detail, str) or detail == "":
                bad.append(
                    f"write_delivery(refused) DeliveryWriteFailed.detail -> {detail!r}, expected a "
                    f"non-empty database error string carried as data"
                )
        # Nothing was inserted, and write_delivery neither commits nor rolls back: the table is still
        # queryable and holds no row.
        outcome, got = _delivery_row(conn, _DELIVERY["message_id"])
        if outcome == "query_error":
            bad.append(
                f"write_delivery(refused) left alert_deliveries unreadable: {type(got).__name__}: {got}. "
                f"An unreadable table is a failed assertion, never evidence of a refused insert"
            )
        elif outcome != "none" or got != 0:
            bad.append(
                f"write_delivery(refused) left {got} row(s) for message_id {_DELIVERY['message_id']!r}, "
                f"expected 0: a refused insert writes nothing"
            )
    conn.close()

    return bad


if __name__ == "__main__":
    failures = probe_write_delivery_failed()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
