# scenario: next_sequence
"""honest-observe generative law for next_sequence's read-failure arm, driven against a REAL in-memory
sqlite connection (never a mock of our own code) exactly as laws_insert_in_transaction.py drives the
write boundaries. The scenario (specs/features/honest-observe.feature, subject next_sequence) fixes the
behaviour this law pins:

  - on a database failure -- for example an OperationalError from a missing event-log table inside the
    caller's open transaction -- next_sequence CATCHES the exception at this boundary and returns a
    SequenceReadFailed carrying the database error in detail; it builds no Fault and NEVER raises, so its
    return is `int | SequenceReadFailed`, recognized by is_sequence_read_failed;
  - on a clean read it returns the next per-aggregate sequence number as a plain int (and that int is NOT
    recognized as the failure arm), pinning the success arm so the probe is not vacuous.

The failure fixture is a real sqlite connection inside an OPEN transaction with NO event-log table ever
created, so next_sequence's SELECT fails at the database -- the same "table absent" idiom
laws_insert_in_transaction.py uses for its failure outcome. The success fixture creates the event-log
table from the module's OWN event_log_schema() manifest, so the columns are never hardcoded; it reuses
that idiom from laws_insert_in_transaction.py / laws_ho.py.

RED today for the right reason: next_sequence runs a bare conn.execute and RAISES the database error on a
missing table (so the failure probe's "does not raise" assertion fails with the raised OperationalError),
and there is no is_sequence_read_failed recognizer and no SequenceReadFailed arm on the success/failure
returns (so the arm cannot be recognized). A `return []`/bare-int stub would also fail this probe: a bare
int for the failure case is not a SequenceReadFailed and carries no detail, and the success case on a
pre-populated log pins a concrete non-trivial int (3), which a `return []` stub cannot produce.
"""

import asyncio
import sqlite3

import honest_observe as HO


def _open_tx_no_table():
    """A real in-memory sqlite connection inside an OPEN transaction with NO event-log table created, so
    next_sequence's per-aggregate SELECT fails at the database. isolation_level is left at the DB-API
    default so the first statement opens an implicit transaction; we open one explicitly as well so the
    read fails inside the caller's open transaction, mirroring the scenario."""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE unrelated (x TEXT)")  # some other table; the event log is still absent.
    conn.execute("BEGIN")  # the caller's open transaction.
    return conn


def _conn_with_log_rows(aggregate_id, highest_sequence):
    """A real in-memory sqlite connection whose event-log table exists (built from the module's OWN
    event_log_schema manifest) and holds rows for aggregate_id at sequences 0..highest_sequence, so a
    clean next_sequence read returns highest_sequence + 1 as a plain int."""
    conn = sqlite3.connect(":memory:")
    manifest = HO.event_log_schema()
    table = manifest["table"]
    columns = ", ".join(f"{col} TEXT" for col in manifest["columns"])
    conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns})")
    for seq in range(highest_sequence + 1):
        conn.execute(
            f"INSERT INTO {table} (aggregate_id, sequence) VALUES (?, ?)",
            (aggregate_id, seq),
        )
    conn.commit()
    return conn


def _is_failure_arm(value):
    """Recognize the SequenceReadFailed arm the way the scenario declares it must be recognized: through
    the module's own pure recognizer is_sequence_read_failed when it exists, falling back to the record
    shape the arm is declared to take (a mapping carrying a `detail` string and NOT the plain int success
    arm). This is a shape test, not a call back into next_sequence, so it is not a circular oracle."""
    recognizer = getattr(HO, "is_sequence_read_failed", None)
    if callable(recognizer):
        return bool(recognizer(value))
    return isinstance(value, dict) and "detail" in value and not isinstance(value, bool)


def probe_next_sequence_read_failure_returns_the_arm():
    """On a database failure (event-log table absent inside the caller's open transaction) next_sequence
    does NOT raise, returns a value is_sequence_read_failed treats as the failure arm, and that arm's
    detail carries the database error string."""
    bad = []
    conn = _open_tx_no_table()
    manifest = HO.event_log_schema()
    table = manifest["table"]

    try:
        got = asyncio.run(HO.next_sequence("ord-missing", conn))
    except Exception as exc:
        bad.append(
            f"next_sequence on a missing event-log table inside an open transaction must CATCH the "
            f"database error and return a SequenceReadFailed, not raise: raised "
            f"{type(exc).__name__}: {exc}"
        )
        return bad

    if not _is_failure_arm(got):
        bad.append(
            f"next_sequence on a database read failure must return the SequenceReadFailed arm "
            f"(is_sequence_read_failed true / a record carrying detail), got {got!r}"
        )
        return bad

    detail = got.get("detail") if isinstance(got, dict) else None
    if not detail:
        bad.append(
            f"the SequenceReadFailed arm must carry the database error in a non-empty detail, got "
            f"detail={detail!r}"
        )
        return bad

    # The detail carries the DATABASE error string: sqlite names the absent event-log table in its
    # OperationalError message ("no such table: <table>").
    if table not in str(detail):
        bad.append(
            f"the SequenceReadFailed detail must carry the database error string naming the missing "
            f"event-log table {table!r}, got detail={detail!r}"
        )

    # It builds no Fault: the failure arm carries ONLY the error string, not the Fault is_err tag.
    if isinstance(got, dict) and got.get("is_err") is not None:
        bad.append(
            f"next_sequence builds no Fault: the SequenceReadFailed arm carries no is_err tag, got {got!r}"
        )
    return bad


def probe_next_sequence_clean_read_returns_plain_int():
    """On a clean read next_sequence returns the next per-aggregate sequence number as a plain int -- one
    past the highest sequence appended for that aggregate -- and that int is NOT recognized as the failure
    arm. A log with sequences 0,1,2 for the aggregate fixes the exact answer 3."""
    bad = []
    conn = _conn_with_log_rows("ord-clean", highest_sequence=2)

    try:
        got = asyncio.run(HO.next_sequence("ord-clean", conn))
    except Exception as exc:
        bad.append(f"next_sequence on a present event-log table must not raise: {type(exc).__name__}: {exc}")
        return bad

    if _is_failure_arm(got):
        bad.append(f"a clean read must NOT be recognized as the SequenceReadFailed arm, got {got!r}")
        return bad

    if got != 3:
        bad.append(
            f"a clean read on a log with sequences 0,1,2 for the aggregate must return the plain int 3 "
            f"(one past the highest), got {got!r}"
        )
    if not isinstance(got, int) or isinstance(got, bool):
        bad.append(f"a clean read must return a plain int, got {type(got).__name__}: {got!r}")
    return bad


def probe_next_sequence_fresh_aggregate_reads_zero():
    """A new aggregate with no rows reads 0: the counter starts at 0 and each appended event lifts the
    next read by one. The explicit boundary (absence of prior rows) case of the success arm."""
    bad = []
    conn = _conn_with_log_rows("ord-other", highest_sequence=0)  # rows exist only for a DIFFERENT aggregate.

    try:
        got = asyncio.run(HO.next_sequence("ord-brand-new", conn))
    except Exception as exc:
        bad.append(f"next_sequence for a fresh aggregate must not raise: {type(exc).__name__}: {exc}")
        return bad

    if _is_failure_arm(got):
        bad.append(f"a clean read for a fresh aggregate must NOT be the failure arm, got {got!r}")
        return bad

    if got != 0:
        bad.append(f"a fresh aggregate with no appended events must read the plain int 0, got {got!r}")
    return bad
