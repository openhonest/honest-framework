"""The boundary: the readers that pull from the world, the output boundaries that write, the
orchestrators that compose the pure core with I/O, and the three unit-1 doors. I/O lives here; the
pure core in pure.py takes data and returns data (P03)."""

import json
import os
import uuid
import time
import asyncio
import honest_observe as HO

from honest_alerts._util import _get, _pick
from honest_alerts.faults import alert_tables_schema, alerts_fault
from honest_alerts.pure import (
    build_ack_event,
    build_message,
    build_registered_type,
    is_failed_arm,
    supervise,
    uuid7_from_parts,
    with_rollback_outcome,
)


NOTHING = None


# The one alert event schema version honest-alerts stamps on the alert.* events it appends. Named
# once so the version the emit seam carries is written in one place.
_ALERT_EVENT_VERSION = "1"


# A table manifest by name out of alert_tables_schema(): the table-touching readers and writers read
# their table name and columns from the manifest rather than hardcoding them (section 10b). A lambda,
# not a column-0 def, so it adds no declared function.
_table_manifest = lambda name: next(filter(lambda table: table["table"] == name, alert_tables_schema()))


# --- readers (pull from the world) -----------------------------------------------------------------

# inherits: hd=python/honest-alerts/honest-alerts.hd::new_message_id -> feature=specs/features/honest-alerts.feature::new_message_id -> test=python/honest-alerts/conformance/laws_new_message_id.py::probe_new_message_id
# hd: new_message_id
def new_message_id():
    """Read the clock and entropy parts from which run_send assembles the message UUID."""
    unix_ms = time.time_ns() // 1_000_000
    random_a = int.from_bytes(os.urandom(2), "big")
    random_b = int.from_bytes(os.urandom(8), "big")
    return {"unix_ms": unix_ms, "random_a": random_a, "random_b": random_b}

# inherits: hd=python/honest-alerts/honest-alerts.hd::now -> feature=specs/features/honest-alerts.feature::now -> test=python/honest-alerts/conformance/laws_now.py::probe_now
# hd: now
def now():
    """Pull the current wall-clock time as epoch seconds UTC (section 3.1, 6.1, 10). It reads the
    clock and nothing else. A reader for the same reason new_message_id is: a clock read inside a pure
    function is the hidden-clock leak the role declaration makes visible."""
    return int(time.time())


# A stored registered-types row decodes message_versions from JSON text back to the version list. A
# lambda over the raw row. A row of None (no record) is the NOTHING answer.
_decode_registered = lambda message_type, versions_text: {
    "message_type": message_type,
    "message_versions": json.loads(versions_text),
}

# inherits: hd=python/honest-alerts/honest-alerts.hd::read_registered_type -> feature=specs/features/honest-alerts.feature::read_registered_type -> test=python/honest-alerts/conformance/laws_read_registered_type.py::probe_read_registered_type
# hd: read_registered_type
async def read_registered_type(message_type, conn):
    """Read the registered-types table for the RegisteredType record of one message_type (section
    3b.2). It returns that type's RegisteredType, carrying the closed set of versions the registering
    application declared, or NOTHING when the type was never registered. conn is the injected PEP 249
    connection, held and passed. It reads the table name and columns from the alert_tables_schema
    manifest rather than hardcoding them (section 10b). run_send invokes it (a NOTHING answer or a
    version outside the set is a client fault build_message returns); run_register_message_type invokes
    it to read the existing registration before deciding the re-registration rule (section 3b.3)."""
    manifest = _table_manifest("alert_registered_types")
    table = manifest["table"]
    # inherits: hd=python/honest-alerts/honest-alerts.hd::_read -> feature=specs/features/honest-alerts.feature::_read decodes a row from an existing registered-types table -> test=python/honest-alerts/conformance/laws_read_registered_type.py::probe_read_registered_type
    # hd: _read
    def _read():
        row = conn.execute(
            f"SELECT message_type, message_versions FROM {table} WHERE message_type = ?",
            (message_type,),
        ).fetchone()
        return _pick(row is None, lambda: NOTHING, lambda: _decode_registered(row[0], row[1]))
    # The registry table may not exist yet on a store with no alerts migration (the send door's
    # unregistered case): a missing table is a declared bounded case meaning no registration, the
    # NOTHING answer, decided by reading sqlite_master rather than by catching a query exception, so
    # absence is a visible branch (P16), not a swallowed defect.
    (present,) = conn.execute(
        "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    return _pick(present == 0, lambda: NOTHING, _read)

# inherits: hd=python/honest-alerts/honest-alerts.hd::read_routes -> feature=specs/features/honest-alerts.feature::read_routes -> test=python/honest-alerts/conformance/laws_read_routes.py::probe_read_routes
# hd: read_routes
async def read_routes(message_type, conn):
    """Read the alert_routes routing table for the routes that could match a message type (section 5,
    6.1). The read returns every AlertRoute whose message_type matches it or wildcard-matches it, which
    the pure supervisor then filters and sorts, so the match decision lives in the pure core. conn is
    the injected PEP 249 connection. It reads the alert_routes table name and columns from the
    alert_tables_schema manifest rather than hardcoding them (section 10b). run_send invokes it and
    passes the routes to supervise."""
    manifest = _table_manifest("alert_routes")
    table = manifest["table"]
    columns = manifest["columns"]
    rows = conn.execute(f"SELECT {', '.join(columns)} FROM {table}").fetchall()
    return [_decode_route(dict(zip(columns, row))) for row in rows]


# One stored alert_routes row decodes its JSON-text columns (channels, escalation) and its integer
# priority back to an AlertRoute; a null escalation stays NOTHING. A lambda over the raw column map.
_decode_json = lambda text: _pick(text is None, lambda: NOTHING, lambda: json.loads(text))
_decode_route = lambda raw: {
    "route_id": raw["route_id"],
    "message_type": raw["message_type"],
    "sender_type": _pick(raw["sender_type"] is None, lambda: NOTHING, lambda: raw["sender_type"]),
    "channels": _decode_json(raw["channels"]),
    "escalation": _decode_json(raw["escalation"]),
    "priority": int(raw["priority"]),
}


# --- output boundaries (write) ---------------------------------------------------------------------

# A JSON-structured column is stored as JSON text, a scalar as its value: the one place the delivery
# and registry writes serialize a column by its declared kind. Named once.
_JSON_COLUMNS = {"channels", "escalation", "message_versions", "recipient"}
_to_cell = lambda column, value: _pick(
    column in _JSON_COLUMNS, lambda: json.dumps(value), lambda: _pick(value is None, lambda: None, lambda: str(value))
)

# inherits: hd=python/honest-alerts/honest-alerts.hd::write_delivery -> feature=specs/features/honest-alerts.feature::write_delivery -> test=python/honest-alerts/conformance/laws_write_delivery.py::probe_write_delivery
# hd: write_delivery
async def write_delivery(delivery, conn):
    """Write one pending delivery record into the alert_deliveries queue table through honest-persist
    (section 6.1). delivery is one Delivery the supervisor produced, status pending. It is a terminus:
    it does only the write and reports its outcome by value, the way honest-observe's write boundaries
    report a WriteOutcome; it constructs no Fault, reads nothing, and never commits or rolls back --
    run_send owns the one transaction (section 6.1). It catches the database error at its own boundary
    and NEVER raises: on a clean insert it returns a DeliveryWriteOk with ok true, and on a refused or
    failed insert it returns a DeliveryWriteFailed carrying the database error string in detail, leaving
    run_send to roll back through rollback_send. It reads the table name and columns from the
    alert_tables_schema manifest rather than hardcoding them (section 10b). run_send invokes it once per
    delivery in the plan and branches the two arms via the pure recognizer is_failed_arm."""
    manifest = _table_manifest("alert_deliveries")
    table = manifest["table"]
    columns = manifest["columns"]
    # delivery_id is this row's key; the supervisor's Delivery carries no id, so the write mints one
    # fresh here at the write boundary, the single place the queue row is formed.
    row = dict(delivery)
    row["delivery_id"] = str(uuid.uuid4())
    values = tuple(_to_cell(column, _get(row, column, None)) for column in columns)
    placeholders = ", ".join("?" for _ in columns)
    # The insert is the one piece of I/O; its driver error is caught here, at the terminus boundary,
    # and reported by value (P03, P24). The DeliveryWriteFailed arm carries the error string so run_send
    # can carry the writer reason into its delivery_write_failed Fault.
    try:
        conn.execute(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})", values)
    except Exception as error:  # the insert's driver refusal, reported by value, never raised past here
        return {"detail": str(error)}
    return {"ok": True}


# inherits: hd=python/honest-alerts/honest-alerts.hd::write_registered_type -> feature=specs/features/honest-alerts.feature::write_registered_type -> test=python/honest-alerts/conformance/laws_write_registered_type.py::probe_write_registered_type
# inherits: hd=python/honest-alerts/honest-alerts.hd::write_registered_type -> feature=specs/features/honest-alerts.feature::write_registered_type returns a refused insert reason without ending the transaction -> test=python/honest-alerts/conformance/laws_write_registered_type_insert_refused.py::probe_write_registered_type_insert_refused
# hd: write_registered_type
async def write_registered_type(registered_type, conn):
    """Write and commit one registration. A driver refusal preserves the caller's transaction."""
    manifest = _table_manifest("alert_registered_types")
    table = manifest["table"]
    columns = manifest["columns"]
    values = tuple(_to_cell(column, _get(registered_type, column, None)) for column in columns)
    placeholders = ", ".join("?" for _ in columns)
    # PEP 249 drivers can expose their own IntegrityError on the connection.
    refusal = getattr(conn, "IntegrityError", ())
    try:
        conn.execute(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})", values)
    except refusal as error:
        return {"ok": False, "reason": str(error)}
    conn.commit()
    return {"ok": True}

# inherits: hd=python/honest-alerts/honest-alerts.hd::emit -> feature=specs/features/honest-alerts.feature::emit -> test=python/honest-alerts/conformance/laws_emit.py::probe_emit
# hd: emit
async def emit(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn):
    """The emit seam into honest-observe: honest-alerts calls honest-observe's frozen emit door to
    append one alert.* event to the event log (section 6.1, 10; honest-observe section 3). Its
    signature is honest-observe.emit's contract exactly as frozen on main, and honest-alerts builds to
    that contract without redefining or widening it; the return is honest-observe's own Event-or-Fault,
    carried out as any. It is a terminus that does only the append; run_send invokes it for alert.sent
    and run_acknowledge for alert.acknowledged. aggregate_type is always alert and aggregate_id is the
    message_id; payload is the Message on alert.sent and the ack payload on alert.acknowledged. The
    append shares the caller's one connection and does not commit here -- run_send commits once so the
    delivery rows and the alert.sent append land in one transaction (section 6.1). honest-observe's emit
    returns a Fault by value on any failure, including a missing event-log table, and never raises past
    this seam, so the seam is a thin pass-through that returns honest-observe's Event or Fault unchanged,
    building no fault and converting nothing. A failed append therefore travels to the orchestrator by
    return (P24)."""
    return await HO.emit(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn)

# inherits: hd=python/honest-alerts/honest-alerts.hd::append_in_transaction -> feature=specs/features/honest-alerts.feature::append_in_transaction -> test=python/honest-alerts/conformance/laws_append_in_transaction_seam.py::probe_seam_appends_without_committing_and_returns_observe_event
# hd: append_in_transaction
async def append_in_transaction(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn):
    """The append_in_transaction seam into honest-observe: honest-alerts calls honest-observe's frozen
    append_in_transaction door to append the alert.sent event onto the caller's own open transaction
    WITHOUT committing (honest-observe section 3.3). It is the peer of the emit seam, built to
    honest-observe's frozen contract without redefining or widening it; the return is honest-observe's
    own Event-or-Fault, carried out as any. The one difference from emit is who owns the commit: it
    writes the event into the caller's open transaction and never commits or rolls back on its own, so
    the commit stays with run_send. event_type is alert.sent; aggregate_type is always alert and
    aggregate_id is the message_id; payload is the Message; conn is the SAME conn run_send writes the
    delivery rows on, already inside run_send's open transaction, so the append and the rows land
    together or not at all when run_send commits. It is a terminus that does only the append; run_send
    invokes it for alert.sent. The seam is a thin pass-through: honest-observe's append_in_transaction
    returns a Fault by value on any failure (including a failed insert or a failed sequence read) and
    never raises past this seam, so the seam builds no fault and converts nothing, returning
    honest-observe's Event-or-Fault unchanged, including the sequence_read stage marker on a read-stage
    failure. run_send reads the returned Event-or-Fault and owns the commit or the rollback."""
    return await HO.append_in_transaction(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn)


# inherits: hd=python/honest-alerts/honest-alerts.hd::begin_send -> feature=specs/features/honest-alerts.feature::begin_send -> test=python/honest-alerts/conformance/laws_begin_send.py::probe_begin_send
# inherits: hd=python/honest-alerts/honest-alerts.hd::begin_send -> feature=specs/features/honest-alerts.feature::begin_send answers active and leaves a pre-open transaction untouched -> test=python/honest-alerts/conformance/laws_begin_send_active.py::probe_begin_send_active
# inherits: hd=python/honest-alerts/honest-alerts.hd::begin_send -> feature=specs/features/honest-alerts.feature::begin_send acquires a transaction under explicit driver autocommit when the driver supports it -> test=python/honest-alerts/conformance/laws_begin_send_autocommit_acquired.py::probe_begin_send_autocommit_acquired
# inherits: hd=python/honest-alerts/honest-alerts.hd::begin_send -> feature=specs/features/honest-alerts.feature::begin_send refuses autocommit False as unavailable and executes nothing -> test=python/honest-alerts/conformance/laws_begin_send_autocommit_false.py::probe_begin_send_autocommit_false
# inherits: hd=python/honest-alerts/honest-alerts.hd::begin_send -> feature=specs/features/honest-alerts.feature::begin_send acquires a transaction on a real SQLite connection under legacy transaction control -> test=python/honest-alerts/conformance/laws_begin_send_legacy_acquired.py::probe_begin_send_legacy_acquired
# inherits: hd=python/honest-alerts/honest-alerts.hd::begin_send -> feature=specs/features/honest-alerts.feature::begin_send answers unavailable when the transaction cannot be established or read -> test=python/honest-alerts/conformance/laws_begin_send_unavailable.py::probe_begin_send_unavailable
# hd: begin_send
async def begin_send(conn):
    # Acquire the send's one owned transaction. autocommit=False keeps a driver transaction open at
    # all times, so a send can never own one. This never commits and never rolls back.
    try:
        match getattr(conn, "autocommit", NOTHING):
            case False:
                return {"answer": "unavailable", "detail": "autocommit=False keeps a transaction open at all times"}
        match conn.in_transaction:
            case True:
                return {"answer": "active", "detail": NOTHING}
        conn.execute("BEGIN")
    except Exception as error:  # reported by value, never raised past here
        return {"answer": "unavailable", "detail": str(error)}
    return {"answer": "acquired", "detail": NOTHING}


# inherits: hd=python/honest-alerts/honest-alerts.hd::commit_send -> feature=specs/features/honest-alerts.feature::commit_send -> test=python/honest-alerts/conformance/laws_commit_send.py::probe_commit_send
# inherits: hd=python/honest-alerts/honest-alerts.hd::commit_send -> feature=specs/features/honest-alerts.feature::commit_send makes the owned writes durable in each supported commit mode -> test=python/honest-alerts/conformance/laws_commit_send_each_mode.py::probe_commit_send_each_mode
# inherits: hd=python/honest-alerts/honest-alerts.hd::commit_send -> feature=specs/features/honest-alerts.feature::commit_send reports a failed commit by value without rolling back -> test=python/honest-alerts/conformance/laws_commit_send_failed_without_rollback.py::probe_commit_send_failed_without_rollback
# hd: commit_send
async def commit_send(conn):
    # conn.commit() does nothing under autocommit=True. A failed commit may leave the transaction
    # open, and run_send ends it through rollback_send.
    try:
        match getattr(conn, "autocommit", NOTHING):
            case True:
                conn.execute("COMMIT")
            case _:
                conn.commit()
    except Exception as error:  # reported by value, never raised past here
        return {"detail": str(error)}
    return {"ok": True}


# inherits: hd=python/honest-alerts/honest-alerts.hd::rollback_send -> feature=specs/features/honest-alerts.feature::rollback_send -> test=python/honest-alerts/conformance/laws_rollback_send.py::probe_rollback_send
# inherits: hd=python/honest-alerts/honest-alerts.hd::rollback_send -> feature=specs/features/honest-alerts.feature::rollback_send reports a driver rollback failure by value -> test=python/honest-alerts/conformance/laws_rollback_send_driver_failure.py::probe_rollback_send_driver_failure
# inherits: hd=python/honest-alerts/honest-alerts.hd::rollback_send -> feature=specs/features/honest-alerts.feature::rollback_send discards the owned writes in each supported commit mode -> test=python/honest-alerts/conformance/laws_rollback_send_each_mode.py::probe_rollback_send_each_mode
# inherits: hd=python/honest-alerts/honest-alerts.hd::rollback_send -> feature=specs/features/honest-alerts.feature::rollback_send succeeds under autocommit True when SQLite already ended the transaction -> test=python/honest-alerts/conformance/laws_rollback_send_transaction_already_ended.py::probe_rollback_send_transaction_already_ended
# hd: rollback_send
async def rollback_send(conn):
    # conn.rollback() does nothing under autocommit=True, and ROLLBACK raises when SQLite has already
    # ended the transaction.
    try:
        match getattr(conn, "autocommit", NOTHING):
            case True:
                match conn.in_transaction:
                    case True:
                        conn.execute("ROLLBACK")
            case _:
                conn.rollback()
    except Exception as error:  # reported by value, never raised past here
        return {"detail": str(error)}
    return {"rolled_back": True}


# Recognize honest-observe's Fault arm (and honest-alerts' own) by the reserved is_err tag. A lambda.
_is_err = lambda value: isinstance(value, dict) and value.get("is_err") is True


# --- orchestrators ---------------------------------------------------------------------------------

# inherits: hd=python/honest-alerts/honest-alerts.hd::run_register_message_type -> feature=specs/features/honest-alerts.feature::run_register_message_type -> test=python/honest-alerts/conformance/laws_run_register_message_type.py::probe_run_register_message_type
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_register_message_type -> feature=specs/features/honest-alerts.feature::run_register_message_type returns an actionable fault when the store write fails -> test=python/honest-alerts/conformance/laws_run_register_message_type_write_failed.py::probe_run_register_message_type_write_failed
# hd: run_register_message_type
async def run_register_message_type(message_type, message_versions, context, conn):
    """Read and validate a registration, then persist a first registration or return a fault."""
    existing = await read_registered_type(message_type, conn)
    decision = build_registered_type(message_type, message_versions, existing)
    match _is_err(decision):
        case True:
            return decision

    registered = decision["registered_type"]
    result = {"message_type": registered["message_type"], "message_versions": registered["message_versions"]}
    match decision["action"]:
        case "noop":
            return result

    outcome = await write_registered_type(registered, conn)
    return _pick(
        outcome["ok"],
        lambda: result,
        lambda: alerts_fault(
            code="registration_write_failed",
            message="the registered-types store write failed; retry the registration or check the connection",
            category="server",
            detail={"message_type": message_type, "reason": outcome["reason"]},
        ),
    )


# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send -> test=python/honest-alerts/conformance/laws_run_send.py::probe_run_send
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send returns an actionable fault when the event append rolls back -> test=python/honest-alerts/conformance/laws_run_send_append_failed.py::probe_run_send_append_failed
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send rolls back and returns append_failed when the alert.sent append faults -> test=python/honest-alerts/conformance/laws_run_send_append_fault_rolls_back.py::probe_run_send_append_fault_rolls_back
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send returns commit_failed by value when the single commit fails -> test=python/honest-alerts/conformance/laws_run_send_commit_failed.py::probe_run_send_commit_failed
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send commits on real SQLite under legacy control and explicit driver autocommit -> test=python/honest-alerts/conformance/laws_run_send_commits_in_each_transaction_mode.py::probe_run_send_commits_in_each_transaction_mode
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send commits the delivery rows and the alert.sent event together on success -> test=python/honest-alerts/conformance/laws_run_send_commits_rows_and_event.py::probe_run_send_commits_rows_and_event
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send rolls back and returns delivery_write_failed when a delivery row write fails -> test=python/honest-alerts/conformance/laws_run_send_delivery_write_failed.py::probe_run_send_delivery_write_failed
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send never produces a split state between the delivery rows and the alert.sent event -> test=python/honest-alerts/conformance/laws_run_send_no_split_state.py::probe_run_send_no_split_state
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send refuses a pre-open caller transaction and leaves it untouched -> test=python/honest-alerts/conformance/laws_run_send_refuses_pre_open_transaction.py::probe_run_send_refuses_pre_open_transaction
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send preserves the triggering fault and the rollback evidence when rollback fails -> test=python/honest-alerts/conformance/laws_run_send_rollback_failure_keeps_both_causes.py::probe_run_send_rollback_failure_keeps_both_causes
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send carries the honest-observe sequence_read marker through append_failed detail -> test=python/honest-alerts/conformance/laws_run_send_sequence_read_passthrough.py::probe_run_send_sequence_read_passthrough
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send returns transaction_unavailable before any write -> test=python/honest-alerts/conformance/laws_run_send_transaction_unavailable.py::probe_run_send_transaction_unavailable
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send returns a validation fault before acquiring a transaction -> test=python/honest-alerts/conformance/laws_run_send_validation_before_acquisition.py::probe_run_send_validation_before_acquisition
# hd: run_send
async def run_send(message_type, recipient, payload, opts, context, conn):
    # The single mutator of the message and the delivery records. It owns one transaction that it
    # acquires through begin_send and ends through commit_send or rollback_send (section 6.1).
    message_id_parts = new_message_id()
    message_id = uuid7_from_parts(**message_id_parts)
    sent_at = now()
    sender = _get(context, "sender", NOTHING)
    registered = await read_registered_type(message_type, conn)
    message = build_message(message_type, recipient, payload, opts, sender, message_id, sent_at, False, registered)
    match _is_err(message):
        case True:
            return message

    routes = await read_routes(message_type, conn)
    plan = supervise(message, routes)

    # Acquire before the first write. A refusal writes, commits and rolls back nothing.
    begun = await begin_send(conn)
    match begun["answer"]:
        case "active":
            return alerts_fault(
                code="transaction_active",
                message="the connection already has a transaction in progress, so nothing was sent. "
                        "Commit or roll back that transaction, then retry the send.",
                category="client",
                detail={"message_id": message_id},
            )
        case "unavailable":
            return alerts_fault(
                code="transaction_unavailable",
                message="a send transaction could not be established, so nothing was sent. "
                        "Pass an open connection whose commit mode lets the send own a transaction.",
                category="server",
                detail={"message_id": message_id, "detail": begun["detail"]},
            )

    # Stage 1: write each delivery row on the owned transaction. A DeliveryWriteFailed rolls the whole
    # transaction back through rollback_send and surfaces the writer reason, so nothing partial is left.
    for delivery in plan["deliveries"]:
        written = await write_delivery(delivery, conn)
        match is_failed_arm(written):
            case True:
                rolled = await rollback_send(conn)
                fault = alerts_fault(
                    code="delivery_write_failed",
                    message="a delivery-row write to alert_deliveries failed, so the send was not committed. "
                            "Check the alert_deliveries table and the connection, then retry the send.",
                    category="server",
                    detail={"message_id": message_id, "detail": written["detail"]},
                )
                return with_rollback_outcome(fault, rolled)

    # Stage 2: append alert.sent onto the SAME open transaction without committing, so the rows and the
    # event share one fate. An honest-observe Fault rolls back and carries observe's own code and detail
    # through, so a read-stage sequence_read marker is not lost at the seam.
    appended = await append_owned_send(
        "alert.sent", "alert", message_id, message, context, _ALERT_EVENT_VERSION, conn
    )
    match _is_err(appended):
        case True:
            rolled = await rollback_send(conn)
            fault = alerts_fault(
                code="append_failed",
                message="the alert.sent append to the event log failed, so the send was not committed. "
                        "Check the event-log connection and retry the send.",
                category="server",
                detail={
                    "message_id": message_id,
                    "observe": _get(appended, "code", NOTHING),
                    "observe_detail": _get(appended, "detail", NOTHING),
                },
            )
            return with_rollback_outcome(fault, rolled)

    # Stage 3: the one owned commit. A CommitFailed is followed by rollback_send; a
    # CommitOk means the delivery rows and the alert.sent append landed together.
    committed = await commit_send(conn)
    match is_failed_arm(committed):
        case True:
            rolled = await rollback_send(conn)
            fault = alerts_fault(
                code="commit_failed",
                message="the send transaction commit failed, so the delivery rows and the alert.sent "
                        "event did not land. Check the database connection and retry the send.",
                category="server",
                detail={"message_id": message_id, "detail": committed["detail"]},
            )
            return with_rollback_outcome(fault, rolled)
    return {"delivered": len(plan["deliveries"])}

# inherits: hd=python/honest-alerts/honest-alerts.hd::run_acknowledge -> feature=specs/features/honest-alerts.feature::run_acknowledge -> test=python/honest-alerts/conformance/laws_run_acknowledge.py::probe_run_acknowledge
# hd: run_acknowledge
async def run_acknowledge(message_id, actor_ref, reply_payload, session, acknowledged_at, context, conn):
    """Run the acknowledge path, the single mutator of the acknowledgment event (section 9.1, 10). It
    hands message_id, actor_ref, reply_payload, session and acknowledged_at to build_ack_event, the
    pure function that assembles the alert.acknowledged payload, then emits alert.acknowledged through
    the emit seam with the message_id as aggregate_id, so the event folds under the same aggregate as
    the alert.sent and feeds the mailbox projection that terminates the message. It returns AckResult on
    a clean emit, or a Fault code ack_append_failed (category server) when the append fails. It returns
    AckResult | Fault so a failed acknowledge bubbles to the door by return."""
    ack_payload = build_ack_event(message_id, actor_ref, reply_payload, session, acknowledged_at)
    # The emit seam appends alert.acknowledged and returns a server Fault by value on any failed append
    # (the seam converts a raised boundary exception to a Fault at the I/O edge). A failed append
    # surfaces as this orchestrator's own ack_append_failed server Fault.
    appended = await emit("alert.acknowledged", "alert", message_id, ack_payload, context, _ALERT_EVENT_VERSION, conn)
    return _pick(
        _is_err(appended),
        lambda: alerts_fault(
            code="ack_append_failed",
            message="the alert.acknowledged append to the event log failed; retry the acknowledge or check the connection",
            category="server",
            detail={"message_id": message_id, "observe": appended.get("code")},
        ),
        lambda: {"message_id": message_id, "acknowledged": True},
    )


# --- doors (the world calls in here; nothing inside the module calls them) -------------------------
# inherits: hd=python/honest-alerts/honest-alerts.hd::register_message_type -> feature=specs/features/honest-alerts.feature::register_message_type -> test=python/honest-alerts/conformance/laws_register_message_type.py::probe_register_message_type
# hd: register_message_type
async def register_message_type(message_type, message_versions, context, conn):
    """The message-type registration door: a registering application declares the closed set of
    message_version values a message_type supports before sending any message of that type (section
    3b.1). The world calls in here and nothing inside the module calls it; it hands its input to
    run_register_message_type and returns what it returns. It returns RegisterResult echoing the type
    and the versions now recorded, or a Fault, never raising. One of the three unit-1 doors."""
    return await run_register_message_type(message_type, message_versions, context, conn)

# inherits: hd=python/honest-alerts/honest-alerts.hd::send -> feature=specs/features/honest-alerts.feature::send -> test=python/honest-alerts/conformance/laws_send.py::probe_send
# hd: send
async def send(message_type, recipient, payload, opts, context, conn):
    """The primary send door: fire and forget with respect to the sender (section 8.1). The world calls
    in here and nothing inside the module calls it; it hands its input to run_send and returns what
    run_send returns. It returns SendResult (the count of deliveries queued) or a Fault, never raising,
    because the calling link decides whether a failed send stops its chain."""
    return await run_send(message_type, recipient, payload, opts, context, conn)

# inherits: hd=python/honest-alerts/honest-alerts.hd::acknowledge -> feature=specs/features/honest-alerts.feature::acknowledge -> test=python/honest-alerts/conformance/laws_run_acknowledge.py::probe_run_acknowledge
# hd: acknowledge
async def acknowledge(message_id, actor_ref, reply_payload, session, acknowledged_at, context, conn):
    """The acknowledge door: records that a recipient acted on a message so the message can terminate
    (section 9.1, 10). The world calls in here and nothing inside the module calls it; it hands its
    input to run_acknowledge and returns what it returns. It returns AckResult or a Fault, never
    raising, for the same reason send does. One of the three unit-1 doors; there is no read_mailbox
    door, because reading a mailbox is a pure projection reached by import (section 4.1)."""
    return await run_acknowledge(message_id, actor_ref, reply_payload, session, acknowledged_at, context, conn)

# inherits: hd=python/honest-alerts/honest-alerts.hd::append_owned_send -> feature=specs/features/honest-alerts.feature::append_owned_send rolls back its transaction when the append is cancelled -> test=python/honest-alerts/conformance/laws_append_owned_send_cancellation.py::probe_append_owned_send_cancellation
# hd: append_owned_send
async def append_owned_send(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn):
    try:
        return await append_in_transaction(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn)
    except asyncio.CancelledError as cancelled:
        rolled = await rollback_send(conn)
        match is_failed_arm(rolled):
            case True:
                cancelled.add_note(f"Alert send rollback failed: {rolled['detail']}")
        raise
