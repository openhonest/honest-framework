# Alerts' SQLite and clock adapters preserve the operation results exposed by boundary.py.

import asyncio
import json
import os
import time
import uuid

from ._util import _get, _pick
from .faults import alert_tables_schema
from .pure import is_failed_arm


_table_manifest = lambda name: next(filter(lambda table: table["table"] == name, alert_tables_schema()))
_JSON_COLUMNS = {"message_versions", "recipient"}
_to_cell = lambda column, value: _pick(
    column in _JSON_COLUMNS, lambda: json.dumps(value), lambda: _pick(value is None, lambda: None, lambda: str(value))
)
_decode_json = lambda text: _pick(text is None, lambda: None, lambda: json.loads(text))
_NO_DRIVER_REFUSAL = ()
_REGISTRY_PRESENT = "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name = ?"


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::sample_message_id -> feature=python/honest-alerts/features/honest-alerts.feature::sample_message_id combines one clock sample and two entropy samples -> test=python/honest-alerts/conformance/laws_new_message_id.py::probe_new_message_id
# hd: sample_message_id
def sample_message_id():
    unix_ns = read_clock_ns()
    random_a = read_entropy(2)
    random_b = read_entropy(8)
    return message_id_parts(unix_ns, random_a, random_b)


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::read_clock_ns -> feature=python/honest-alerts/features/honest-alerts.feature::read_clock_ns returns the wall clock in native nanoseconds -> test=python/honest-alerts/conformance/laws_new_message_id.py::probe_new_message_id
# hd: read_clock_ns
def read_clock_ns():
    return time.time_ns()


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::read_entropy -> feature=python/honest-alerts/features/honest-alerts.feature::read_entropy reads exactly the requested entropy bytes -> test=python/honest-alerts/conformance/laws_new_message_id.py::probe_new_message_id
# hd: read_entropy
def read_entropy(size):
    return os.urandom(size)


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::message_id_parts -> feature=python/honest-alerts/features/honest-alerts.feature::message_id_parts converts clock and entropy samples into UUID parts -> test=python/honest-alerts/conformance/laws_store.py::probe_message_id_parts
# hd: message_id_parts
def message_id_parts(unix_ns, random_a, random_b):
    return {
        "unix_ms": unix_ns // 1_000_000,
        "random_a": int.from_bytes(random_a, "big"),
        "random_b": int.from_bytes(random_b, "big"),
    }


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::query_one -> feature=python/honest-alerts/features/honest-alerts.feature::query_one returns one raw row for a prepared parameterized query -> test=python/honest-alerts/conformance/laws_store.py::probe_query_one
# hd: query_one
def query_one(conn, sql, params):
    return conn.execute(sql, params).fetchone()


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::query_all -> feature=python/honest-alerts/features/honest-alerts.feature::query_all returns all raw rows for a prepared query -> test=python/honest-alerts/conformance/laws_store.py::probe_query_all
# hd: query_all
def query_all(conn, sql):
    return conn.execute(sql).fetchall()


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::select_columns -> feature=python/honest-alerts/features/honest-alerts.feature::select_columns prepares a query for the requested columns in order -> test=python/honest-alerts/conformance/laws_store.py::probe_select_columns
# hd: select_columns
def select_columns(table, columns):
    return f"SELECT {', '.join(columns)} FROM {table}"


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::load_registered_type -> feature=python/honest-alerts/features/honest-alerts.feature::load_registered_type reads a registration when the registry table exists -> test=python/honest-alerts/conformance/laws_read_registered_type.py::probe_read_registered_type
# hd: load_registered_type
def load_registered_type(message_type, conn):
    manifest = _table_manifest("alert_registered_types")
    table = manifest["table"]
    (present,) = query_one(conn, _REGISTRY_PRESENT, (table,))
    match present:
        case 0:
            return None
    row = query_one(conn, registered_type_query(table), (message_type,))
    return _read(row)


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::registered_type_query -> feature=python/honest-alerts/features/honest-alerts.feature::registered_type_query prepares the registration lookup with a bound type parameter -> test=python/honest-alerts/conformance/laws_store.py::probe_registered_type_query
# hd: registered_type_query
def registered_type_query(table):
    return f"SELECT message_type, message_versions FROM {table} WHERE message_type = ?"


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::_read -> feature=specs/features/honest-alerts.feature::_read decodes a row from an existing registered-types table -> test=python/honest-alerts/conformance/laws_read_registered_type.py::probe_read_registered_type
# hd: _read
def _read(row):
    return _pick(
        row is None,
        lambda: None,
        lambda: {"message_type": row[0], "message_versions": json.loads(row[1])},
    )


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::load_routes -> feature=python/honest-alerts/features/honest-alerts.feature::load_routes loads all routes in the driver order for supervision -> test=python/honest-alerts/conformance/laws_read_routes.py::probe_read_routes
# hd: load_routes
def load_routes(conn):
    manifest = _table_manifest("alert_routes")
    columns = manifest["columns"]
    rows = query_all(conn, select_columns(manifest["table"], columns))
    return decode_routes(columns, rows)


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::decode_routes -> feature=python/honest-alerts/features/honest-alerts.feature::decode_routes decodes raw route columns and nullable JSON fields -> test=python/honest-alerts/conformance/laws_store.py::probe_decode_routes
# hd: decode_routes
def decode_routes(columns, rows):
    routes = []
    for row in rows:
        raw = dict(zip(columns, row))
        routes.append({
            "route_id": raw["route_id"],
            "message_type": raw["message_type"],
            "sender_type": raw["sender_type"],
            "channels": _decode_json(raw["channels"]),
            "escalation": _decode_json(raw["escalation"]),
            "priority": int(raw["priority"]),
        })
    return routes


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::prepare_insert -> feature=python/honest-alerts/features/honest-alerts.feature::prepare_insert prepares parameterized SQL and serialized values in manifest order -> test=python/honest-alerts/conformance/laws_store.py::probe_prepare_insert
# hd: prepare_insert
def prepare_insert(table, row):
    manifest = _table_manifest(table)
    columns = manifest["columns"]
    values = tuple(_to_cell(column, _get(row, column, None)) for column in columns)
    placeholders = ", ".join("?" for _ in columns)
    sql = f"INSERT INTO {manifest['table']} ({', '.join(columns)}) VALUES ({placeholders})"
    return sql, values


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::read_delivery_uuid -> feature=python/honest-alerts/features/honest-alerts.feature::read_delivery_uuid reads a fresh UUID for one delivery row -> test=python/honest-alerts/conformance/laws_store.py::probe_read_delivery_uuid
# hd: read_delivery_uuid
def read_delivery_uuid():
    return uuid.uuid4()


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::insert_delivery -> feature=python/honest-alerts/features/honest-alerts.feature::insert_delivery queues a delivery on the supplied transaction -> test=python/honest-alerts/conformance/laws_write_delivery.py::probe_write_delivery
# hd: insert_delivery
def insert_delivery(delivery, conn):
    row = dict(delivery)
    row["delivery_id"] = str(read_delivery_uuid())
    sql, values = prepare_insert("alert_deliveries", row)
    failure = execute_insert(conn, sql, values, Exception)
    return finish_outcome(failure, "ok")


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::insert_registration -> feature=python/honest-alerts/features/honest-alerts.feature::insert_registration commits a clean registration and preserves a refused transaction -> test=python/honest-alerts/conformance/laws_write_registered_type_insert_refused.py::probe_write_registered_type_insert_refused
# hd: insert_registration
def insert_registration(registration, conn):
    sql, values = prepare_insert("alert_registered_types", registration)
    failure = execute_insert(conn, sql, values, registration_refusal(conn))
    match failure:
        case True:
            commit_registration(conn)
        case _:
            return refused_insert(failure)
    return finish_outcome(failure, "ok")


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::registration_refusal -> feature=python/honest-alerts/features/honest-alerts.feature::registration_refusal reads the integrity exception advertised by the connection -> test=python/honest-alerts/conformance/laws_store.py::probe_registration_refusal
# hd: registration_refusal
def registration_refusal(conn):
    return getattr(conn, "IntegrityError", _NO_DRIVER_REFUSAL)


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::execute_insert -> feature=python/honest-alerts/features/honest-alerts.feature::execute_insert executes the prepared insert and surfaces the specified driver refusal -> test=python/honest-alerts/conformance/laws_store.py::probe_execute_insert
# hd: execute_insert
def execute_insert(conn, sql, values, refusal):
    try:
        conn.execute(sql, values)
    except refusal as error:
        return error
    return True


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::commit_registration -> feature=python/honest-alerts/features/honest-alerts.feature::commit_registration commits the supplied registration connection -> test=python/honest-alerts/conformance/laws_write_registered_type.py::probe_write_registered_type
# hd: commit_registration
def commit_registration(conn):
    conn.commit()


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::refused_insert -> feature=python/honest-alerts/features/honest-alerts.feature::refused_insert preserves the driver reason in a registration refusal -> test=python/honest-alerts/conformance/laws_store.py::probe_refused_insert
# hd: refused_insert
def refused_insert(failure):
    return {"ok": False, "reason": str(failure)}


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::acquire_send -> feature=python/honest-alerts/features/honest-alerts.feature::acquire_send reports acquisition on the supplied send connection -> test=python/honest-alerts/conformance/laws_begin_send.py::probe_begin_send
# hd: acquire_send
def acquire_send(conn):
    return begin_outcome(begin_owned(conn))


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::begin_owned -> feature=python/honest-alerts/features/honest-alerts.feature::begin_owned begins a transaction only when the connection can hand send ownership -> test=python/honest-alerts/conformance/laws_begin_send_active.py::probe_begin_send_active
# hd: begin_owned
def begin_owned(conn):
    try:
        match getattr(conn, "autocommit", None):
            case False:
                return "driver_managed"
        match conn.in_transaction:
            case True:
                return "active"
        conn.execute("BEGIN")
    except Exception as error:
        return error
    return "acquired"


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::begin_outcome -> feature=python/honest-alerts/features/honest-alerts.feature::begin_outcome converts each transaction acquisition observation into its outcome -> test=python/honest-alerts/conformance/laws_store.py::probe_begin_outcome
# hd: begin_outcome
def begin_outcome(observation):
    match observation:
        case "driver_managed":
            return {"answer": "unavailable", "detail": "autocommit=False keeps a transaction open at all times"}
        case "active" | "acquired":
            return {"answer": observation, "detail": None}
        case _:
            return {"answer": "unavailable", "detail": str(observation)}


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::commit_owned -> feature=python/honest-alerts/features/honest-alerts.feature::commit_owned commits the owned send using the active driver mode -> test=python/honest-alerts/conformance/laws_commit_send_each_mode.py::probe_commit_send_each_mode
# hd: commit_owned
def commit_owned(conn):
    # Driver commit is a no-op under explicit autocommit.
    try:
        match getattr(conn, "autocommit", None):
            case True:
                conn.execute("COMMIT")
            case _:
                conn.commit()
    except Exception as error:
        return error
    return True


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::rollback_owned -> feature=python/honest-alerts/features/honest-alerts.feature::rollback_owned rolls back the owned send when a rollback is still needed -> test=python/honest-alerts/conformance/laws_rollback_send_each_mode.py::probe_rollback_send_each_mode
# hd: rollback_owned
def rollback_owned(conn):
    # Under explicit autocommit SQLite may already have ended the transaction.
    try:
        match getattr(conn, "autocommit", None):
            case True:
                match conn.in_transaction:
                    case True:
                        conn.execute("ROLLBACK")
            case _:
                conn.rollback()
    except Exception as error:
        return error
    return True


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::finish_send -> feature=python/honest-alerts/features/honest-alerts.feature::finish_send runs the selected transaction action and returns its outcome -> test=python/honest-alerts/conformance/laws_store.py::probe_finish_send
# hd: finish_send
def finish_send(conn, finish, success_key):
    return finish_outcome(finish(conn), success_key)


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::finish_outcome -> feature=python/honest-alerts/features/honest-alerts.feature::finish_outcome preserves driver errors and operation-specific success keys -> test=python/honest-alerts/conformance/laws_store.py::probe_finish_outcome
# hd: finish_outcome
def finish_outcome(observation, success_key):
    match observation:
        case True:
            return {success_key: True}
        case _:
            return {"detail": str(observation)}


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::append_with_rollback -> feature=python/honest-alerts/features/honest-alerts.feature::append_with_rollback rolls back the same connection before propagating a cancelled append -> test=python/honest-alerts/conformance/laws_append_owned_send_cancellation.py::probe_append_owned_send_cancellation
# hd: append_with_rollback
async def append_with_rollback(append, rollback, event_type, aggregate_type, aggregate_id, payload, context, event_version, conn):
    result = await append_attempt(append, event_type, aggregate_type, aggregate_id, payload, context, event_version, conn)
    match result:
        case asyncio.CancelledError() as cancelled:
            rolled = await rollback(conn)
            match is_failed_arm(rolled):
                case True:
                    note_rollback_failure(cancelled, rollback_failure_note(rolled["detail"]))
            raise cancelled
        case _:
            return result


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::append_attempt -> feature=python/honest-alerts/features/honest-alerts.feature::append_attempt returns the append response or its cancellation -> test=python/honest-alerts/conformance/laws_store.py::probe_append_attempt
# hd: append_attempt
async def append_attempt(append, event_type, aggregate_type, aggregate_id, payload, context, event_version, conn):
    try:
        return await append(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn)
    except asyncio.CancelledError as cancelled:
        return cancelled


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::rollback_failure_note -> feature=python/honest-alerts/features/honest-alerts.feature::rollback_failure_note formats the rollback diagnostic with the driver detail -> test=python/honest-alerts/conformance/laws_store.py::probe_rollback_failure_note
# hd: rollback_failure_note
def rollback_failure_note(detail):
    return f"Alert send rollback failed: {detail}"


# inherits: hd=python/honest-alerts/honest-alerts-store.hd::note_rollback_failure -> feature=python/honest-alerts/features/honest-alerts.feature::note_rollback_failure attaches a prepared diagnostic to the original cancellation -> test=python/honest-alerts/conformance/laws_store.py::probe_note_rollback_failure
# hd: note_rollback_failure
def note_rollback_failure(cancelled, note):
    cancelled.add_note(note)
