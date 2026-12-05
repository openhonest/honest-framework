# scenario: rollback_send rolls back the caller transaction and reports its outcome by value
"""Red test for the rollback_send scenario of honest-alerts (specs/features/honest-alerts.feature).

rollback_send is an output boundary (honest-alerts.hd, section 6.1, role boundary_out, awaited):

  "rolls back run_send's one owned transaction on the caller's conn, discarding every uncommitted
   delivery row and the uncommitted alert.sent append"
  "conn is a standard DB-API connection (PEP 249), the same conn run_send wrote the delivery rows and
   appended alert.sent on, already inside the transaction run_send opened"
  "It is a thin terminus doing only the rollback and reporting its outcome by value as a RollbackOutcome,
   the peer of write_delivery and commit_send: it builds no Fault and never raises"
  "it returns a RollbackOutcome whose rolled_back is true when the caller transaction was rolled back"

THE REAL DB. conn is a PEP-249 connection, so this probe drives the REAL rollback_send against a REAL
in-memory sqlite connection -- never a mock of our own code. The probe opens a transaction on that
connection by writing an uncommitted row, calls rollback_send(conn), and then OBSERVES the effect on the
real connection: the uncommitted row is gone and the transaction is closed. The assertion is the observed
effect of the boundary, not the value it returns, so there is no circular oracle.

NON-VACUOUS. A stub body (`return None`, `return {}`, or a body that never calls conn.rollback) leaves the
uncommitted row sitting in the open transaction and leaves conn.in_transaction True, so the row-gone and
transaction-closed assertions fail; and such a stub does not return {"rolled_back": True}, so the
return-value assertion fails too. The expected value {"rolled_back": True} is a literal, non-trivial value
the scenario fixes ("rolled_back is true when the caller transaction was rolled back").

The .hd signature is rollback_send(conn) -> RollbackOutcome, awaited. RollbackOutcome is the flat record
{rolled_back: bool} (honest-alerts.hd type RollbackOutcome).

Run directly:
  cd python && uv run --package honest-alerts \
    python honest-alerts/conformance/laws_rollback_send.py
"""

import asyncio
import sqlite3

from honest_alerts import rollback_send


# ---------------------------------------------------------------------------------------------------
# The real DB-API connection. A single throwaway table is enough to make a transaction observable: an
# uncommitted INSERT opens a transaction that a real rollback must discard. isolation_level is left at
# sqlite3's default so the INSERT begins a transaction (conn.in_transaction goes True) that only a
# commit or rollback closes -- the exact transaction run_send would own.
# ---------------------------------------------------------------------------------------------------

def _conn_with_uncommitted_row():
    """A real in-memory sqlite connection carrying one UNCOMMITTED row, so a transaction is open. The
    table is committed into existence first (schema is not what we are rolling back); the row that must
    be discarded is inserted but never committed."""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE t (id TEXT)")
    conn.commit()
    conn.execute("INSERT INTO t (id) VALUES ('uncommitted')")
    # no commit: the row sits in an open transaction, exactly the state run_send hands rollback_send
    return conn


def _row_count(conn):
    """How many rows table t holds right now, read off the real conn."""
    return conn.execute("SELECT COUNT(*) FROM t").fetchone()[0]


def _run(conn):
    """Call the real rollback_send once, awaiting it (the .hd marks rollback_send awaited). Returns
    ('ok', value) or ('raised', exc)."""
    try:
        return ("ok", asyncio.run(rollback_send(conn)))
    except Exception as exc:
        return ("raised", exc)


def probe_rollback_send():
    """rollback_send rolls back the caller's open transaction on the given conn: the uncommitted row is
    discarded and the transaction is closed, and it reports its outcome by value as a RollbackOutcome
    whose rolled_back is True. It is a thin terminus that builds no Fault and never raises. The rollback
    is observed on the real connection, not inferred from the returned value."""
    bad = []
    conn = _conn_with_uncommitted_row()

    # precondition: the uncommitted row is present and a transaction is open, or the probe is not
    # exercising a rollback at all.
    if _row_count(conn) != 1 or not conn.in_transaction:
        conn.close()
        return [
            "probe setup failed: expected one uncommitted row in an open transaction before "
            f"rollback_send, got count={_row_count(conn)} in_transaction={conn.in_transaction}"
        ]

    kind, result = _run(conn)

    if kind == "raised":
        bad.append(
            f"rollback_send raised {type(result).__name__}: {result}; it is a thin terminus that "
            f"builds no Fault and NEVER raises"
        )
        conn.close()
        return bad

    # Effect observed on the real connection: the uncommitted row is gone...
    remaining = _row_count(conn)
    if remaining != 0:
        bad.append(
            f"rollback_send left {remaining} uncommitted row(s), expected 0: it must discard every "
            f"uncommitted row by rolling back the caller transaction"
        )

    # ...and the transaction is closed.
    if conn.in_transaction:
        bad.append(
            "rollback_send left the transaction open (conn.in_transaction True), expected it closed: "
            "the rollback must end the caller's one owned transaction"
        )
    conn.close()

    # Reported by value: a RollbackOutcome whose rolled_back is True.
    expected = {"rolled_back": True}
    if result != expected:
        bad.append(
            f"rollback_send returned {result!r}, expected RollbackOutcome {expected!r}: it reports its "
            f"outcome by value and rolled_back is true when the caller transaction was rolled back"
        )

    return bad


if __name__ == "__main__":
    failures = probe_rollback_send()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
