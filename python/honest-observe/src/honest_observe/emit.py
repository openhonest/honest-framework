"""The emit path: the readers that pull the impure parts, the single write boundary, the orchestrator
that is the one mutator of the event value, and the door the world calls (honest-observe.hd, section
3).

new_event_id reads the random source; event_timestamp reads the clock; next_sequence and append_event
read and write the injected event-log connection conn. run_emit is the single mutator of the event
value: it pulls the three impure parts, extracts the auth and meta partitions, hands them to the pure
build_event, and appends the one envelope through append_event, applying each return into the one
value. emit is the one door the world calls; it delegates to run_emit and returns what it returns.
A fault travels in the return value as a bare union arm (Event | Fault); nothing here raises past the
boundary.
"""

import datetime
import inspect
import json
import os
import time
import uuid

from honest_type import is_fault

from honest_observe._util import _pick
from honest_observe.events import build_event, extract_auth, extract_meta
from honest_observe.schema import event_log_schema
from honest_observe.types import Event, Fault, WriteOutcome, observe_fault

# The envelope columns that are open maps and so travel to the text log as JSON (section 2.1): the
# payload and the two partitions. A declared, bounded set keyed by column name, so the one append
# serializes each column by its declared shape rather than re-testing a value's runtime type (P14).
_JSON_COLUMNS = frozenset({"payload", "auth", "meta"})


def new_event_id():
    """Pull one fresh event id from the random source: a UUID v7, time-ordered so the log sorts by
    creation without a separate column (section 2.1, 3). It reads random (the UUID v7 random bits) and
    the clock only to order; two reads never return the same value. A reader, not a pure fn, because a
    fresh id is a read of the world."""
    unix_ms = time.time_ns() // 1_000_000
    rand = int.from_bytes(os.urandom(10), "big")
    # UUID v7 layout: 48-bit unix_ms, version 7, 12 random bits, variant, 62 random bits.
    rand_a = rand & 0x0FFF
    rand_b = (rand >> 12) & 0x3FFFFFFFFFFFFFFF
    value = (unix_ms & 0xFFFFFFFFFFFF) << 80
    value |= 0x7 << 76
    value |= rand_a << 64
    value |= 0x2 << 62
    value |= rand_b
    return str(uuid.UUID(int=value))


def event_timestamp():
    """Pull the current wall-clock time as an ISO-8601 microsecond UTC string, the event's timestamp
    (section 2.1, 3). It reads the clock and nothing else. A reader for the same reason new_event_id
    is: a clock read inside a pure function is the hidden-clock leak the role declaration surfaces."""
    now = datetime.datetime.now(datetime.timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.%f") + "Z"


async def next_sequence(aggregate_id, conn):
    """Read the event log for the next per-aggregate sequence number, a counter unique and increasing
    within one aggregate_id (section 3.2). The next value is one past the highest sequence already
    appended for this aggregate, so a new aggregate reads 0 and each appended event lifts the next read
    by one. It never writes -- a reader derives the counter from the append-only log, it does not keep a
    separate counter. conn is the injected connection; awaited because the read is I/O. On a clean read
    it returns the next per-aggregate sequence number as a plain int. On a database failure -- for
    example an OperationalError from a missing event-log table inside the caller's open transaction --
    it catches the exception at this boundary and returns a SequenceReadFailed carrying the error in
    detail. It builds no Fault and never raises. The orchestrators branch on the arm via the pure
    recognizer is_sequence_read_failed."""
    table = event_log_schema()["table"]
    try:
        result = conn.execute(
            f"SELECT COALESCE(MAX(sequence), -1) + 1 AS next_sequence FROM {table} WHERE aggregate_id = :aggregate_id",
            {"aggregate_id": aggregate_id},
        )
        # Persist §7 returns dict rows after awaiting. DB-API callers return a cursor directly.
        match inspect.isawaitable(result):
            case True:
                row, = (await result)["rows"]
                return int(row["next_sequence"])
            case _:
                sequence, = result.fetchone()
                return int(sequence)
    except Exception as exc:
        return {"detail": str(exc)}


# hd: is_sequence_read_failed
def is_sequence_read_failed(value):
    """Recognize the SequenceReadFailed arm of next_sequence's `int | SequenceReadFailed` return, the
    read-side peer of how honest-type's is_fault recognizes the Fault arm of a value | Fault union
    (honest-observe.hd). It is true when value is a SequenceReadFailed -- the failure arm's record
    shape, a mapping carrying a `detail` key (which the plain int success arm is not) -- and false when
    it is the plain int success arm. Pure: a shape test, no world, no fault. run_emit and
    run_append_in_transaction invoke it to branch next_sequence's return exactly as they branch on
    is_fault."""
    return _pick(
        isinstance(value, dict),
        lambda: "detail" in value,
        lambda: False,
    )


# hd: append_event
async def append_event(event, schema, conn):
    """Append one built envelope to the append-only event log through the injected connection and
    report the raw write outcome (section 3). schema is the event-log table manifest -- the table and
    columns to write -- that run_emit computed with event_log_schema and handed in, so this boundary
    consumes the supplied schema rather than reading it itself and stays a thin write (section 1.3,
    section 10). The log is append-only, so this issues no update or delete. awaited because the append
    is I/O. It does ONLY the write: on a clean write it returns a WriteOutcome ok true with empty
    detail, and on a failed write it catches the database exception at this boundary and returns a
    WriteOutcome ok false carrying the error string. It builds no Fault and never raises -- a boundary
    is a terminus, so run_emit reads this outcome and builds the emit_failed Fault."""
    table = schema["table"]
    columns = schema["columns"]
    placeholders = ", ".join(f":{column}" for column in columns)
    column_list = ", ".join(columns)
    values = {column: _to_cell(column, event[column]) for column in columns}
    try:
        result = conn.execute(f"INSERT INTO {table} ({column_list}) VALUES ({placeholders})", values)
        match inspect.isawaitable(result):
            case True:
                await result
                await conn.commit()
            case _:
                conn.commit()
    except Exception as exc:
        return {"ok": False, "detail": str(exc)}
    return {"ok": True, "detail": ""}


# Serialize one envelope field to a text cell by its declared column kind: a map column (payload, auth,
# meta) as JSON, every other column as its own string form, so the one append writes each column through
# the shape its name declares rather than re-testing the value's runtime type (P14). A lambda, not a def,
# because it is a private serialization helper, the same way honest-auth's _util helpers are lambdas.
_to_cell = lambda column, value: _pick(column in _JSON_COLUMNS, lambda: json.dumps(value), lambda: str(value))


# Turn the WriteOutcome append_event reported into run_emit's return (section 3): the appended Event on
# a clean write, or the emit_failed Fault built via observe_fault on a failed one, naming the retry
# action and carrying the write error for the operator. A closed two-row decision keyed on outcome["ok"],
# not an if ladder (P01); run_emit owns this fault because append_event, a terminus boundary, may not
# call the pure constructor (P24). A lambda, not a def, so it adds no column-0 function to the declared
# set, the same reason honest-auth's _util helpers are lambdas.
_emit_outcome = lambda event, outcome: _pick(
    outcome["ok"],
    lambda: event,
    lambda: observe_fault(
        code="emit_failed",
        message=f"the event-log append failed for event {event.get('event_id')!r}; retry the emit or check the log connection",
        detail={"detail": outcome["detail"]},
    ),
)


# hd: insert_in_transaction
async def insert_in_transaction(event, schema, conn):
    """Insert one built envelope into the event log on the CALLER's connection, inside the transaction
    the caller already opened, and do NOT commit (honest-observe.hd, section 3.3). The peer of
    append_event: schema is the event-log table manifest -- the table and columns to write -- that
    run_append_in_transaction computed with event_log_schema and handed in, so this boundary consumes
    the supplied schema rather than reading it itself and stays a thin write (section 1.3, section 10).
    Built from the SAME per-column cell serialization as append_event, minus the commit: it issues one
    parameterized INSERT and returns, leaving the row uncommitted for the caller to commit or roll back.
    awaited because the insert is I/O. It does ONLY the write: on a clean insert it returns a
    WriteOutcome ok true with empty detail, and when the insert reports or raises a failure it catches
    the database exception at this boundary and returns a WriteOutcome ok false carrying the error
    string. It constructs no Fault and never raises -- run_append_in_transaction reads this outcome and
    builds the append_failed Fault. The side is database:caller, never database:given: observe writes
    into a connection it does not own and does not commit."""
    table = schema["table"]
    columns = schema["columns"]
    placeholders = ", ".join(f":{column}" for column in columns)
    column_list = ", ".join(columns)
    values = {column: _to_cell(column, event[column]) for column in columns}
    try:
        result = conn.execute(f"INSERT INTO {table} ({column_list}) VALUES ({placeholders})", values)
        match inspect.isawaitable(result):
            case True:
                await result
    except Exception as exc:
        return {"ok": False, "detail": str(exc)}
    return {"ok": True, "detail": ""}


# Turn the WriteOutcome insert_in_transaction reported into run_append_in_transaction's return (section
# 3.3): the appended Event on a clean insert, or the append_failed Fault built via observe_fault on a
# failed one, naming the retry action and carrying the insert error for the operator. A closed two-row
# decision keyed on outcome["ok"], not an if ladder (P01); run_append_in_transaction owns this fault
# because insert_in_transaction, a terminus boundary, may not call the pure constructor (P24). append_failed
# is identified by code alone -- observe faults carry no category field. A lambda, not a def, so it adds no
# column-0 function to the declared set, the same reason _emit_outcome is a lambda.
_append_outcome = lambda event, outcome: _pick(
    outcome["ok"],
    lambda: event,
    lambda: observe_fault(
        code="append_failed",
        message=f"the transactional insert on the caller's connection failed for event {event.get('event_id')!r}; the caller's transaction is left open and untouched to roll back, or retry the append",
        detail={"detail": outcome["detail"]},
    ),
)


# The read-stage fault for each path: when next_sequence returns the SequenceReadFailed arm the
# orchestrator builds its stage-appropriate Fault via observe_fault WITHOUT writing, naming a
# sequence_read stage marker so a reader can tell a read-stage failure from a write-stage one and
# carrying the database error from the arm's detail (section 3.2, 3.3). run_emit builds emit_failed and
# run_append_in_transaction builds append_failed; both own the fault because observe_fault is pure and a
# forward orchestrator -> pure call is legal (P24). A lambda, not a def, so it adds no column-0 function
# to the declared set, the same reason _emit_outcome is a lambda.
_emit_read_fault = lambda arm: observe_fault(
    code="emit_failed",
    message="the per-aggregate sequence read failed before the event was built; nothing was appended -- retry the emit or check the log connection",
    detail={"stage": "sequence_read", "detail": arm["detail"]},
)

_append_read_fault = lambda arm: observe_fault(
    code="append_failed",
    message="the per-aggregate sequence read failed before the event was built; nothing was written and the caller's transaction is left open and untouched to roll back",
    detail={"stage": "sequence_read", "detail": arm["detail"]},
)


# The two write paths as DATA (P01), so what separated the old _append_and_decide and _insert_and_decide
# nested helpers is a row in this table, not two near-identical bodies. Each row names the write boundary
# to call and the outcome decider that turns its WriteOutcome into the path's return: the emit path writes
# through append_event and decides with _emit_outcome (code emit_failed); the transaction path writes
# through insert_in_transaction and decides with _append_outcome (code append_failed). run_emit reads the
# "emit" row and run_append_in_transaction the "transaction" row, each by a literal constant key, so both
# orchestrators run the SAME post-build dispatch shape and differ only by the row they read.
_WRITE_PATHS = {
    "emit": (append_event, _emit_outcome, _emit_read_fault),
    "transaction": (insert_in_transaction, _append_outcome, _append_read_fault),
}


# hd: run_append_in_transaction
async def run_append_in_transaction(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn):
    """Run the transactional-append path: build the SAME envelope as run_emit, through the SAME
    build_event, and write it on the caller's connection WITHOUT committing (section 3.3). It pulls the
    three impure parts -- new_event_id, event_timestamp, next_sequence (the sequence read on the caller's
    conn, which the one-database guarantee lets it share with the caller's rows) -- extracts the auth and
    meta partitions from context, and hands them all to build_event, which assembles and validates one
    immutable envelope; no pure function mutates, run_append_in_transaction applies each return into the
    one value. On a build_event Fault (an empty required field) it returns the Fault without writing,
    leaving the caller's transaction untouched. Otherwise it calls event_log_schema for the event-log
    table manifest (the table and columns to write) and passes that schema data into
    insert_in_transaction along with the built event, so the write boundary consumes the schema rather
    than reading it itself (section 1.3, section 10). It writes through insert_in_transaction, reads
    the WriteOutcome, and returns the event on a clean insert or builds the append_failed Fault via
    observe_fault (code append_failed) when the insert reports or raises a failure. It owns the fault
    construction because insert_in_transaction is a boundary terminus that may not call the pure
    constructor. It never commits and never rolls back. awaited because next_sequence and
    insert_in_transaction are I/O."""
    event_id = new_event_id()
    timestamp = event_timestamp()
    sequence = await next_sequence(aggregate_id, conn)
    # The "transaction" row of _WRITE_PATHS: the non-committing write boundary, the write-outcome
    # decider, and the read-stage fault builder this path returns when the sequence read fails.
    write, decide, read_fault = _WRITE_PATHS["transaction"]
    schema = event_log_schema()

    async def _return_read_fault():
        # next_sequence returned the SequenceReadFailed arm: build the append_failed Fault with a
        # sequence_read stage marker WITHOUT building the event or writing anything, leaving the
        # caller's transaction open and untouched to roll back (section 3.2, 3.3).
        return read_fault(sequence)

    async def _build_and_write():
        # next_sequence returned a plain int: apply it into the envelope and proceed exactly as today.
        auth = extract_auth(context)
        meta = extract_meta(context)
        event = build_event(
            event_type,
            event_version,
            aggregate_type,
            aggregate_id,
            payload,
            auth,
            meta,
            event_id,
            timestamp,
            sequence,
        )

        async def _return_fault():
            # build_event faulted on an empty required field: return the Fault without writing.
            return event

        async def _write_and_decide():
            # build_event produced an Event: insert through the row's boundary with the schema this
            # orchestrator computed, read the WriteOutcome, and return the Event or the row's Fault.
            outcome = await write(event, schema, conn)
            return decide(event, outcome)

        chosen = _pick(is_fault(event), _return_fault, _write_and_decide)
        return await chosen

    after_read = _pick(is_sequence_read_failed(sequence), _return_read_fault, _build_and_write)
    return await after_read


async def run_emit(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn):
    """Run the emit path and be the single mutator of the event value (section 3). It pulls the three
    impure parts -- new_event_id, event_timestamp, next_sequence -- extracts the auth and meta
    partitions from context, and hands them all to build_event, which assembles and validates one
    immutable envelope; no pure function mutates, run_emit applies each return into the one value. On a
    build_event Fault (an empty required field) it returns the Fault without writing; otherwise it
    calls event_log_schema for the event-log table manifest (the table and columns to write) and passes
    that schema data into append_event along with the built event, so the write boundary consumes the
    schema rather than reading it itself (section 1.3, section 10). It appends through append_event,
    reads the WriteOutcome, and returns the event on a clean write or builds the emit_failed Fault via
    observe_fault on a failed one. awaited because next_sequence and append_event are I/O."""
    event_id = new_event_id()
    timestamp = event_timestamp()
    sequence = await next_sequence(aggregate_id, conn)
    # The "emit" row of _WRITE_PATHS: the write boundary, the write-outcome decider, and the read-stage
    # fault builder this path returns when the sequence read fails.
    write, decide, read_fault = _WRITE_PATHS["emit"]
    schema = event_log_schema()

    async def _return_read_fault():
        # next_sequence returned the SequenceReadFailed arm: build the emit_failed Fault with a
        # sequence_read stage marker WITHOUT building the event or writing anything, so there is no
        # partial append and the fault bubbles to the door (section 3.2).
        return read_fault(sequence)

    async def _build_and_write():
        # next_sequence returned a plain int: apply it into the envelope and proceed exactly as today.
        auth = extract_auth(context)
        meta = extract_meta(context)
        event = build_event(
            event_type,
            event_version,
            aggregate_type,
            aggregate_id,
            payload,
            auth,
            meta,
            event_id,
            timestamp,
            sequence,
        )

        async def _return_fault():
            # build_event faulted on an empty required field: return the Fault without writing.
            return event

        async def _write_and_decide():
            # build_event produced an Event: append through the row's boundary with the schema this
            # orchestrator computed, read the WriteOutcome, and return the Event or the row's Fault.
            outcome = await write(event, schema, conn)
            return decide(event, outcome)

        chosen = _pick(is_fault(event), _return_fault, _write_and_decide)
        return await chosen

    after_read = _pick(is_sequence_read_failed(sequence), _return_read_fault, _build_and_write)
    return await after_read


async def emit(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn):
    """The one door that writes an event to the log, called from inside an application chain link
    declared at the boundary (section 3, 3.1). The world calls in here and nothing inside the module
    calls it; it hands its input to run_emit and returns what run_emit returns -- the appended Event or
    a Fault. awaited because run_emit is. It returns Event | Fault rather than raising, because the
    calling link decides whether a failed emit stops its chain."""
    return await run_emit(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn)


# hd: append_in_transaction
async def append_in_transaction(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn):
    """The SECOND event-writer door, a peer of emit and never a change to it (section 3.3). A caller that
    writes its own rows and an event that must share their fate calls in here: it appends one event on a
    connection the caller already holds, inside the transaction the caller already opened, and it does
    NOT commit -- commit and rollback stay with the caller. The world calls in here and nothing inside
    the module calls it; it hands its input to run_append_in_transaction and returns what it returns --
    the appended Event, build_event's validation Fault on an empty required field, or the append_failed
    Fault as data when the insert reports or raises. awaited because run_append_in_transaction is. It
    builds the exact same envelope as emit, through the same build_event, so an event written this way is
    indistinguishable in the log from one emit wrote; the only difference is who owns the commit. It
    never raises to the caller and never commits or rolls back."""
    return await run_append_in_transaction(event_type, aggregate_type, aggregate_id, payload, context, event_version, conn)
