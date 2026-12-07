# scenario: the append_in_transaction seam passes honest-observe's append through on the caller's conn without committing
# inherits: hd=python/honest-alerts/honest-alerts.hd::append_in_transaction -> feature=specs/features/honest-alerts.feature::append_in_transaction
"""Red test for the `append_in_transaction` scenario of honest-alerts (specs/features/honest-alerts.feature).

Scenario clauses under test:
  "it calls honest-observe's frozen append_in_transaction door to append the alert.sent event onto the
   caller's own open transaction WITHOUT committing ... the return is honest-observe's own Event-or-Fault
   ... the one difference from the emit seam is who owns the commit: it writes the event into the caller's
   open transaction and never commits or rolls back on its own ... the seam is a thin pass-through that
   builds no fault and converts nothing, because honest-observe's append_in_transaction returns a Fault
   by value on any failure and never raises past this seam ... a returned Observe Fault passes through
   unchanged, carrying honest-observe's own code and detail (including a sequence_read stage marker on a
   read-stage failure)."

The .hd signature is honest-observe.append_in_transaction's frozen contract exactly:
  `append_in_transaction(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn) -> any`
(awaited; the return is honest-observe's own Event-or-Fault, carried out as any).

`append_in_transaction` is an output-boundary seam, so it is tested by asserting the effect it records
and the value it returns. honest-observe is a REAL dependency here, not mocked: the event log is built
in a REAL in-memory SQLite from honest-observe's `event_log_schema()` manifest, and the pass-through
claim is proved by comparing the seam's return against the REAL honest-observe
`append_in_transaction` door's own return on an identically-set-up connection -- not a hand-built oracle,
and not a value recomputed from the function under test.

The commit distinction (the one thing that separates this seam from `emit`) is pinned behaviourally:
the schema is committed first, then an explicit transaction is opened holding ONLY the append; after
the seam call the alert event row is visible on that same conn (the append landed), and after
`conn.rollback()` the row is gone while the table itself survives -- which can only be true if the seam
never committed. A seam that committed (like `emit` does) would leave the row after rollback, and this
case would fail.

Load-bearing against a stub: a body of `return None` (or `return {}`, or the identity of an argument)
appends nothing, so Case (a) finds zero rows on the conn and its return is not honest-observe's Event;
and it does not reproduce honest-observe's own `append_failed` / `sequence_read` Fault, so Case (b)
fails too. Only a real call through to honest-observe's frozen door lands the row on the open
transaction and returns honest-observe's own Event-or-Fault unchanged.
"""
import sqlite3

import honest_observe as HO

from honest_alerts import append_in_transaction

# The one event this seam appends: an alert.sent event about one message. Literal, non-trivial values
# the law pins -- written out here, never recomputed from the function under test.
_EVENT_TYPE = "alert.sent"
_AGGREGATE_TYPE = "alert"
_AGGREGATE_ID = "msg-7f3c0000-0000-7000-8000-000000000042"
_PAYLOAD = {"message_id": _AGGREGATE_ID, "message_type": "billing.invoice_due", "subject_label_id": "lbl-9"}
_CONTEXT = {"auth": {"actor_id": "actor-1"}, "meta": {"trace": "t-7"}}
_EVENT_VERSION = "1"

_ARGS = (_EVENT_TYPE, _AGGREGATE_TYPE, _AGGREGATE_ID, _PAYLOAD, _CONTEXT, _EVENT_VERSION)


def _log_conn_schema_committed():
    """A real in-memory SQLite event log built from honest-observe's event_log_schema() manifest, with
    the schema COMMITTED and then a fresh explicit transaction opened holding only the append.

    The manifest names the envelope columns and indexes but does not fix per-column SQL types
    (honest-observe serializes payload/auth/meta as JSON text and every other column via str()), so the
    columns are TEXT. Committing the DDL first and then opening an explicit transaction means a later
    conn.rollback() discards only the append, not the table -- the single shape that can prove the seam
    did not commit.
    """
    manifest = HO.event_log_schema()
    table = manifest["table"]
    conn = sqlite3.connect(":memory:")
    column_defs = ", ".join(f"{column} TEXT" for column in manifest["columns"])
    conn.execute(f"CREATE TABLE {table} ({column_defs})")
    for index in manifest["indexes"]:
        index_columns = ", ".join(index["columns"])
        conn.execute(f"CREATE INDEX {index['name']} ON {table} ({index_columns})")
    conn.commit()
    conn.isolation_level = None
    conn.execute("BEGIN")
    return conn, table


def _log_conn_missing_in_open_transaction():
    """A real in-memory SQLite connection inside an OPEN transaction with NO event-log table: the
    condition honest-observe's append_in_transaction returns an `append_failed` Fault for BY VALUE (its
    sequence read catches the OperationalError and folds it into the read-failed arm), never raising."""
    conn = sqlite3.connect(":memory:")
    conn.isolation_level = None
    conn.execute("BEGIN")
    return conn


async def probe_seam_appends_without_committing_and_returns_observe_event():
    """Case (a): on a clean conn the seam returns honest-observe's Event (not a Fault); the alert event
    row is present on that conn but UNCOMMITTED -- visible on the conn, and rolled back by conn.rollback(),
    proving the seam did not commit. Pass-through is proved by comparing the seam's return against the
    REAL honest-observe append_in_transaction door's own return on an identically-set-up conn."""
    bad = []

    # The seam, on its own open transaction.
    seam_conn, table = _log_conn_schema_committed()
    # honest-observe's own door, on an identically-set-up open transaction: the pass-through reference.
    observe_conn, _ = _log_conn_schema_committed()
    try:
        seam_return = await append_in_transaction(*_ARGS, seam_conn)
        observe_return = await HO.append_in_transaction(*_ARGS, observe_conn)

        # The append landed on the seam's open transaction: exactly one row, visible on this conn.
        visible = seam_conn.execute(
            f"SELECT event_type, aggregate_type, aggregate_id, payload FROM {table} WHERE aggregate_id = ?",
            (_AGGREGATE_ID,),
        ).fetchall()

        # The seam never committed: rolling the conn back discards the append, and the TABLE survives
        # (so the empty result is the rollback, not a vanished schema). A seam that committed -- as emit
        # does -- would leave the row here, and this case would fail.
        seam_conn.rollback()
        after_rollback = seam_conn.execute(
            f"SELECT aggregate_id FROM {table} WHERE aggregate_id = ?",
            (_AGGREGATE_ID,),
        ).fetchall()
        table_still_there = seam_conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table,),
        ).fetchall()
    finally:
        seam_conn.close()
        observe_conn.close()

    # The return is honest-observe's own Event, not a Fault.
    if not isinstance(seam_return, dict):
        bad.append(f"append_in_transaction returned {seam_return!r}, expected honest-observe's Event dict")
        return bad
    if seam_return.get("is_err"):
        bad.append(f"append_in_transaction returned a Fault {seam_return!r}, expected honest-observe's Event on a clean append")

    # Pass-through, not an oracle: the seam's echoed Event fields equal honest-observe's own door's.
    # (event_id/timestamp/sequence are per-call and not compared; the echoed input fields are the ones
    # the seam must carry through unchanged.)
    if isinstance(observe_return, dict):
        for field in ("event_type", "aggregate_type", "aggregate_id", "payload"):
            if seam_return.get(field) != observe_return.get(field):
                bad.append(
                    f"append_in_transaction Event {field}={seam_return.get(field)!r} did not pass "
                    f"through honest-observe's own {field}={observe_return.get(field)!r}"
                )
    else:
        bad.append(f"honest-observe's own append_in_transaction returned {observe_return!r}, expected an Event")

    # The echoed Event also carries exactly the literal inputs (pins concrete values a stub cannot make).
    for field, expect in (("event_type", _EVENT_TYPE), ("aggregate_type", _AGGREGATE_TYPE), ("aggregate_id", _AGGREGATE_ID), ("payload", _PAYLOAD)):
        if seam_return.get(field) != expect:
            bad.append(f"append_in_transaction Event {field}={seam_return.get(field)!r}, expected {expect!r}")

    # The append landed on the open transaction before any commit.
    if len(visible) != 1:
        bad.append(f"append_in_transaction left {len(visible)} rows visible on the open transaction, expected 1")
    else:
        row_event_type, row_aggregate_type, row_aggregate_id, _row_payload = visible[0]
        if (row_event_type, row_aggregate_type, row_aggregate_id) != (_EVENT_TYPE, _AGGREGATE_TYPE, _AGGREGATE_ID):
            bad.append(
                f"append_in_transaction landed ({row_event_type!r}, {row_aggregate_type!r}, {row_aggregate_id!r}), "
                f"expected ({_EVENT_TYPE!r}, {_AGGREGATE_TYPE!r}, {_AGGREGATE_ID!r})"
            )

    # It never committed: rollback discarded the append, but the table itself is still there.
    if after_rollback:
        bad.append(
            f"append_in_transaction COMMITTED the append -- {after_rollback!r} survived conn.rollback(); "
            f"the seam must leave the commit to run_send and never commit on its own"
        )
    if not table_still_there:
        bad.append("the event-log table did not survive conn.rollback(); the uncommitted-row check is not sound")

    return bad


async def probe_seam_passes_observe_fault_through_unchanged():
    """Case (b): on a conn where honest-observe's append fails BY RETURN (the event-log/sequence-read
    condition), the seam returns that honest-observe Fault UNCHANGED, by value, with no raise. Proved by
    comparing the seam's returned Fault against the REAL honest-observe door's own returned Fault for the
    identical failing condition -- equal dicts, carrying honest-observe's own code and detail."""
    bad = []

    seam_conn = _log_conn_missing_in_open_transaction()
    observe_conn = _log_conn_missing_in_open_transaction()
    try:
        seam_return = await append_in_transaction(*_ARGS, seam_conn)
        observe_return = await HO.append_in_transaction(*_ARGS, observe_conn)
        seam_tables = seam_conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    finally:
        seam_conn.close()
        observe_conn.close()

    # It did NOT raise (the call returned) and the value is honest-observe's own Fault arm, passed
    # through unchanged: the seam builds no fault and converts nothing, so it must equal, by value,
    # honest-observe's own door's Fault for the same failing condition.
    if not isinstance(seam_return, dict) or seam_return.get("is_err") is not True:
        bad.append(f"append_in_transaction returned {seam_return!r}, expected honest-observe's Fault arm passed through")
        return bad
    if seam_return != observe_return:
        bad.append(
            f"append_in_transaction returned {seam_return!r}, expected honest-observe's own Fault "
            f"{observe_return!r} unchanged (the seam must convert nothing)"
        )

    # The passed-through code and read-stage detail are honest-observe's own, not an alerts-built code.
    if seam_return.get("code") != "append_failed":
        bad.append(f"append_in_transaction Fault code={seam_return.get('code')!r}, expected honest-observe's 'append_failed' unchanged")
    detail = seam_return.get("detail")
    if not isinstance(detail, dict) or detail.get("stage") != "sequence_read":
        bad.append(f"append_in_transaction Fault detail={detail!r}, expected the honest-observe read-stage marker detail['stage'] == 'sequence_read'")

    # The seam created no tables of its own on a conn with no log.
    if seam_tables:
        bad.append(f"append_in_transaction created unexpected tables on a conn with no log: {seam_tables!r}")

    return bad
