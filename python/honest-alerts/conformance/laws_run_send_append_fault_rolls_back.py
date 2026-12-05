# scenario: run_send rolls back and returns append_failed when append_in_transaction returns a Fault
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send rolls back and returns append_failed when the alert.sent append faults
"""Red test for the "a Fault from append_in_transaction rolls back" run_send scenario of honest-alerts.

The clauses under test are the ones the scenario fixes (specs/features/honest-alerts.feature, Scenario
"run_send rolls back and returns append_failed when the alert.sent append faults", and the run_send .hd
note, section 6.1 / 6b):

  "conn: any is a real database connection where the delivery rows write clean but the
   append_in_transaction seam returns an honest-observe Fault"
  "it invokes rollback_send, commits nothing, and appends no alert.sent event"
  "it returns a bare append_failed Fault with category server built via alerts_fault"
  "no delivery rows and no alert.sent event remain after the rollback"
  "detail.message_id carries the generated message ID for the failed send"
  "detail.observe carries honest-observe's own code from the append Fault and detail.observe_detail
   carries honest-observe's own detail, so the append Fault passes its code and detail through into the
   returned Fault at the seam"

HOW THE APPEND FAULT IS INDUCED, THE HONEST WAY. The scenario requires the append to fault BY RETURN
(an honest-observe Fault carried out by value), never a raise crossing the seam. honest-observe's
append_in_transaction returns its append_failed Fault by value when the per-aggregate sequence read
fails: next_sequence runs `SELECT COALESCE(MAX(sequence), -1) + 1 FROM honest_event_log WHERE
aggregate_id = ?`, catches the database error at that boundary, and returns a SequenceReadFailed arm,
so run_append_in_transaction returns an append_failed Fault carrying a sequence_read stage marker
WITHOUT building the event or writing anything (honest-observe emit.py run_append_in_transaction /
next_sequence; honest-observe section 3.2, 3.3). This probe induces exactly that condition the honest
way: it creates the real honest_event_log table from honest-observe's own declared manifest but WITHOUT
the `sequence` column, so the real SQLite sequence-read SELECT errors at the boundary and
append_in_transaction returns its honest-observe Fault by value -- confirmed directly below with a real
honest_observe.append_in_transaction call, so the induction itself is not assumed. The event-log table
is present and fully queryable, so the committed-state counts the scenario asserts are honestly
observable (only the sequence read fails, by return). No mock of our own code: the real run_send drives
the real honest-observe seam against a real in-memory SQLite connection.

THE REAL DB. conn is a standard DB-API connection (PEP 249) shared by the three alerts-owned tables and
the honest-observe event log on one conn (honest-alerts.hd run_send note, section 6.1 / 10b). The four
tables are CREATEd from the modules' own declared manifests (the laws_run_send.py / laws_ho.py idiom),
so the probe never hardcodes the coder's columns; a registered type for order.placed (version v1) and a
matching dom route are seeded as real rows so run_send reaches the write path.

THE ASSERTIONS are read directly off the committed rows on the real conn after run_send returns:
  * run_send returns a Fault (is_err true, recognized by honest_type.is_fault -- NOTHING recomputed from
    run_send, so no circular oracle) with the literal non-trivial code "append_failed" and category
    "server";
  * detail.message_id is a non-empty string (the generated message ID for the failed send);
  * alert_deliveries has ZERO committed rows and honest_event_log has ZERO alert.sent rows -- the
    rolled-back transaction, read off present and queryable tables, never inferred from an error;
  * the connection is left closed (not in a transaction), so nothing partial is committed.

The .hd signature is run_send(message_type, recipient, payload, opts, context, conn), awaited.
"""

import asyncio
import sqlite3

import honest_observe as HO
from honest_type import is_fault

from honest_alerts import run_send
from laws_run_send import (
    _GIVEN,
    _create_from_manifest,
    _seed,
    _table_manifest,
)


def _event_log_columns_without_sequence():
    """honest-observe's declared event-log columns with the `sequence` column removed, read from the
    module's own manifest so the probe never hardcodes the column list. Dropping `sequence` is what
    makes the real next_sequence SELECT error at the boundary, so append_in_transaction returns its
    honest-observe Fault by value (the sequence_read stage) rather than by a raise."""
    return [col for col in HO.event_log_schema()["columns"] if col != "sequence"]


def _conn_append_faults_by_return():
    """A real in-memory SQLite connection carrying the three alerts tables and the event log on one
    conn, seeded with the matching registered type and dom route. The event-log table is built WITHOUT
    the `sequence` column, so the delivery rows write clean but the real honest-observe sequence read
    errors and append_in_transaction returns its Fault by value. The table is present and queryable, so
    the committed counts are observable."""
    conn = sqlite3.connect(":memory:")
    _create_from_manifest(conn, _table_manifest("alert_routes"))
    _create_from_manifest(conn, _table_manifest("alert_deliveries"))
    _create_from_manifest(conn, _table_manifest("alert_registered_types"))
    columns = _event_log_columns_without_sequence()
    conn.execute(
        "CREATE TABLE IF NOT EXISTS honest_event_log ("
        + ", ".join(f"{col} TEXT" for col in columns)
        + ")"
    )
    _seed(conn)
    conn.commit()
    return conn


def _fault_field(fault, name):
    """Read one field off an honest-observe/alerts Fault, whether it is a dict arm or a record."""
    return fault.get(name) if isinstance(fault, dict) else getattr(fault, name, None)


def _confirm_append_faults_by_value(conn):
    """Prove the induction before trusting it AND capture honest-observe's OWN returned Fault for the
    identical induced condition, so the pass-through assertions compare run_send's result against the
    real honest-observe door's own code and detail -- read, never recomputed from run_send, so no
    circular oracle. The REAL honest_observe.append_in_transaction, called on this conn, must return an
    honest-observe Fault BY VALUE (is_err true), never raise. If it does not, the scenario's precondition
    ("the append_in_transaction seam returns an honest-observe Fault") is not actually set up and every
    downstream assertion would be judging the wrong world.

    Returns (bad, observe_code, observe_detail): bad is the induction-failure list (empty when the
    induction holds), observe_code is honest-observe's own fault code, observe_detail its own detail."""
    try:
        appended = asyncio.run(
            HO.append_in_transaction(
                "alert.sent",
                "alert",
                "probe-aggregate",
                {"check": True},
                {"auth": {}, "meta": {}},
                "v1",
                conn,
            )
        )
    except Exception as exc:  # the seam must return a Fault by value, never raise past this boundary
        return ([f"induction broken: append_in_transaction raised {type(exc).__name__}: {exc}"], None, None)
    if not is_fault(appended):
        return (
            [
                f"induction broken: append_in_transaction returned {appended!r}, expected an honest-observe "
                f"Fault by value so run_send's append step faults as the scenario requires"
            ],
            None,
            None,
        )
    observe_code = _fault_field(appended, "code")
    observe_detail = _fault_field(appended, "detail")
    # The confirming call did not write (sequence read failed first); roll back its open transaction so
    # the run_send under test starts from the same seeded, committed state.
    conn.rollback()
    return ([], observe_code, observe_detail)


def _committed_delivery_rows(conn):
    """Committed alert_deliveries rows, as ("rows", n) when read or ("query_error", exc) when not -- a
    failed read is surfaced, never collapsed into zero committed rows."""
    table = _table_manifest("alert_deliveries")["table"]
    try:
        row = conn.execute(f"SELECT count(*) FROM {table}").fetchone()
    except Exception as exc:
        return ("query_error", exc)
    return ("rows", int(row[0]))


def _committed_alert_sent_rows(conn):
    """Committed alert.sent rows on the event log, as ("rows", n) or ("query_error", exc). The table is
    present on this path, so the read returns a count; a read error is surfaced, never counted as 0."""
    table = HO.event_log_schema()["table"]
    try:
        row = conn.execute(
            f"SELECT count(*) FROM {table} WHERE event_type = ?", ("alert.sent",)
        ).fetchone()
    except Exception as exc:
        return ("query_error", exc)
    return ("rows", int(row[0]))


def probe_run_send_append_fault_rolls_back():
    """When the delivery rows write clean but append_in_transaction returns an honest-observe Fault by
    value, run_send rolls back and returns a bare append_failed server Fault, leaving NO committed
    delivery row and NO committed alert.sent event. The committed state is read off present, queryable
    tables on the one real conn; the Fault is recognized by honest_type.is_fault, nothing recomputed
    from run_send, so the probe is neither circular nor vacuous (it pins the literal code/category)."""
    bad = []
    conn = _conn_append_faults_by_return()
    try:
        induction, observe_code, observe_detail = _confirm_append_faults_by_value(conn)
        bad.extend(induction)
        if bad:
            return bad

        try:
            result = asyncio.run(
                run_send(
                    _GIVEN["message_type"],
                    _GIVEN["recipient"],
                    _GIVEN["payload"],
                    _GIVEN["opts"],
                    _GIVEN["context"],
                    conn,
                )
            )
        except Exception as exc:
            return [
                f"run_send raised {type(exc).__name__}: {exc}; a rolled-back append is a returned Fault, "
                f"never a raise (run_send returns SendResult | Fault by the bare union)"
            ]

        deliveries = _committed_delivery_rows(conn)
        sent = _committed_alert_sent_rows(conn)
        in_transaction = conn.in_transaction
    finally:
        conn.close()

    if not is_fault(result):
        bad.append(
            f"run_send -> {result!r}; expected a Fault arm (is_err true): an honest-observe Fault from "
            f"the append_in_transaction seam must be surfaced by return, never swallowed"
        )
    else:
        code = result.get("code") if isinstance(result, dict) else getattr(result, "code", None)
        category = result.get("category") if isinstance(result, dict) else getattr(result, "category", None)
        detail = result.get("detail") if isinstance(result, dict) else getattr(result, "detail", None)
        if code != "append_failed":
            bad.append(f"run_send Fault code -> {code!r}, expected 'append_failed' (section 6b)")
        if category != "server":
            bad.append(f"run_send Fault category -> {category!r}, expected 'server' (section 6b)")
        message_id = detail.get("message_id") if isinstance(detail, dict) else None
        if not isinstance(message_id, str) or not message_id:
            bad.append(
                f"append_failed detail.message_id -> {message_id!r}, expected the generated message ID "
                f"(a non-empty string) for the failed send"
            )
        # The seam pass-through (scenario clause: "detail.observe carries honest-observe's own code from
        # the append Fault and detail.observe_detail carries honest-observe's own detail, so the append
        # Fault passes its code and detail through into the returned Fault at the seam"). The expected
        # values are honest-observe's OWN code and detail, read off the real append_in_transaction door
        # for the identical induced condition above -- not recomputed from run_send, so not circular, and
        # not pinned to any sequence_read stage marker: this is the GENERAL append-fault pass-through.
        observe = detail.get("observe") if isinstance(detail, dict) else None
        observe_d = detail.get("observe_detail") if isinstance(detail, dict) else None
        if observe != observe_code:
            bad.append(
                f"append_failed detail.observe -> {observe!r}, expected honest-observe's own fault code "
                f"{observe_code!r} from the append Fault carried through the seam (section 6b)"
            )
        if observe_d != observe_detail:
            bad.append(
                f"append_failed detail.observe_detail -> {observe_d!r}, expected honest-observe's own "
                f"detail {observe_detail!r} from the append Fault carried through the seam (section 6b)"
            )

    if deliveries != ("rows", 0):
        bad.append(
            f"after the rolled-back append, committed alert_deliveries -> {deliveries!r}, expected "
            f"('rows', 0): rollback_send must discard every delivery row (section 6.1)"
        )
    if sent != ("rows", 0):
        bad.append(
            f"after the rolled-back append, committed alert.sent rows -> {sent!r}, expected ('rows', 0): "
            f"no alert.sent event is appended when the append seam faults (section 6.1)"
        )
    if in_transaction:
        bad.append("run_send left a transaction open after the rolled-back append; nothing must be left uncommitted")

    return bad


if __name__ == "__main__":
    failures = probe_run_send_append_fault_rolls_back()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
