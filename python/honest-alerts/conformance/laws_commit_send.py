# scenario: commit_send commits the caller transaction and reports its outcome by value
# inherits: hd=python/honest-alerts/honest-alerts.hd::commit_send -> feature=specs/features/honest-alerts.feature::commit_send
"""Red test for the commit_send scenario of honest-alerts (specs/features/honest-alerts.feature):
"commit_send".

commit_send(conn) is a thin terminus boundary (honest-alerts.hd line 228-229, scenario lines 477-488):
it commits run_send's one owned transaction on the caller's conn, so the delivery rows written through
write_delivery and the alert.sent append written through append_in_transaction land together. It does
ONLY the commit and reports its outcome BY VALUE:

  Then it commits run_send's one owned transaction on the caller's conn ...
  And it is a thin terminus doing only the commit and reporting its outcome by value, the peer of
      write_delivery and rollback_send: it builds no Fault and never raises
  And on a clean commit it returns a CommitOk with ok true
  And on a commit the driver refuses or that fails (for example an OperationalError at commit time) it
      catches the database error at this boundary and returns a CommitFailed carrying the error string
      in detail

CommitOk = { ok: bool } with ok true is the success arm (honest-alerts.hd line 224). CommitFailed =
{ detail: str } carrying the driver reason is the failure arm (line 225); it is NOT a Fault, carries
only the database error string, and commit_send NEVER raises.

THE REAL DB. conn is a standard DB-API connection (PEP 249). This probe drives the REAL commit_send
against a REAL in-memory sqlite connection -- never a mock of our own code.

  (a) the ok arm: a clean conn carrying an uncommitted row in an open write transaction. commit_send
      returns a CommitOk (ok true), the row is durably committed, and the transaction is closed. The
      clean conn and its committed-state readers are reused from the shared harness in laws_run_send.py
      (_base_conn builds the four tables on one conn exactly as the module's own laws do; _delivery_rows
      reads the committed alert_deliveries count), so the probe never hardcodes the coder's columns.
  (b) the failed arm: a connection whose commit() fails. The failure is induced by a COMPOSITION
      wrapper (_FailingCommitConnection holds self._raw = sqlite3.connect and delegates every attribute
      through __getattr__, overriding only commit() to raise a real sqlite3.OperationalError), matching
      honest-persist's _SqliteQueryConnection composition idiom -- NOT a subclass of sqlite3.Connection.
      commit_send must catch that driver error at its own boundary and return a CommitFailed carrying
      the reason in detail, and it must NOT raise.

NON-VACUOUS. Case (a) pins the literal non-trivial outputs: a CommitOk with ok EXACTLY True, and the
previously-uncommitted alert_deliveries row count being EXACTLY 1 after the commit (and the transaction
closed, conn.in_transaction False). A stub `return {"ok": True}` that never calls conn.commit() leaves
the row uncommitted and the transaction open, failing the durability and in_transaction assertions.
Case (b) pins that the real driver error is caught and returned by value (a CommitFailed carrying the
driver reason as a non-empty str) and that commit_send does NOT raise -- a stub that re-raises, or one
that returns a CommitOk, fails. Neither arm is recomputed from commit_send, so there is no circular
oracle.

The .hd signature is commit_send(conn) -> CommitOk | CommitFailed, awaited.
"""

import asyncio
import sqlite3

from honest_alerts import commit_send

# Reuse the shared honest-alerts conformance harness for the clean real-DB build and the honest
# committed-state reader. No mock of our own code; a REAL in-memory sqlite connection built exactly as
# the module's own laws build theirs.
from laws_run_send import _base_conn, _delivery_rows, _table_manifest


class _FailingCommitConnection:
    """A real PEP 249 connection whose commit() fails, assembled by COMPOSITION, not inheritance
    (honest-persist's _SqliteQueryConnection idiom, laws_hp.py line 3112): it holds a real sqlite3
    connection as self._raw, delegates every attribute through __getattr__ so execute / rollback /
    close / in_transaction all reach the real driver, and overrides ONLY commit() to raise a real
    sqlite3.OperationalError -- the driver-at-commit-time failure the scenario names. It is never a
    subclass of sqlite3.Connection."""

    def __init__(self):
        self._raw = sqlite3.connect(":memory:")
        self.reason = "disk I/O error at commit"

    def commit(self):
        raise sqlite3.OperationalError(self.reason)

    def __getattr__(self, name):
        # Only reached for attributes this wrapper does not define itself (commit, _raw, reason are
        # defined), so every other call -- execute, rollback, close, in_transaction -- hits the real
        # driver.
        return getattr(self._raw, name)


def _is_commit_ok(value):
    """True when value is the CommitOk success arm (honest-alerts.hd type CommitOk = { ok: bool }),
    read directly off the record -- nothing recomputed from commit_send, so no circular oracle."""
    if isinstance(value, dict):
        return value.get("ok") is True
    return getattr(value, "ok", None) is True


def _is_commit_failed_shape(value):
    """True when value is the CommitFailed failure arm (honest-alerts.hd type CommitFailed = { detail:
    str }): a record carrying a detail string and NOT the CommitOk ok-true success arm. Read directly
    off the record, nothing recomputed."""
    if _is_commit_ok(value):
        return False
    detail = value.get("detail") if isinstance(value, dict) else getattr(value, "detail", None)
    return isinstance(detail, str) and detail != ""


def _detail(value):
    """The detail string carried on a CommitFailed arm, read off the record."""
    if isinstance(value, dict):
        return value.get("detail")
    return getattr(value, "detail", None)


def _call(conn):
    """Call the real commit_send once, awaiting it (the .hd marks commit_send awaited). Returns
    ('value', v) or ('raised', e); a raise breaks the never-raises terminus contract the scenario pins."""
    try:
        return ("value", asyncio.run(commit_send(conn)))
    except Exception as exc:  # commit_send must return by the union arm, never raise
        return ("raised", exc)


# ---------------------------------------------------------------------------------------------------
# The two cases, as data. Each states its connection in full and the arm its run must produce, plus for
# the ok arm the durable-commit facts (the previously-uncommitted row committed, the transaction closed)
# and for the failed arm that the driver error was caught and returned by value without a raise. There
# is no further absence row: the two arms of commit_send's union ARE the two cases the scenario fixes.
# ---------------------------------------------------------------------------------------------------

def probe_commit_send():
    """commit_send commits the caller's one owned transaction and reports its outcome by value: on a
    clean conn with an uncommitted row it returns a CommitOk (ok true), the row is durably committed and
    the transaction is closed; on a conn whose commit() fails it catches the driver error and returns a
    CommitFailed carrying the reason in detail, and it never raises. A thin terminus: no Fault, no raise."""
    bad = []

    # --- Case (a): the ok arm. A clean conn carrying an uncommitted delivery row in an open write
    # transaction. commit_send must return a CommitOk, durably commit the row, and close the transaction.
    conn = _base_conn()  # seeded + committed by the harness, so the transaction starts closed
    try:
        deliveries = _table_manifest("alert_deliveries")
        # Open a write transaction and leave one uncommitted row in it. sqlite3's default isolation
        # opens an implicit transaction on the first DML, so in_transaction becomes True here.
        conn.execute(
            f"INSERT INTO {deliveries['table']} ({deliveries['columns'][0]}) VALUES (?)",
            ("probe-delivery-id",),
        )
        if not conn.in_transaction:
            bad.append(
                "harness setup: the uncommitted INSERT did not open a transaction, so the ok case "
                "cannot distinguish a real commit from a no-op"
            )
        kind, result = _call(conn)
        if kind == "raised":
            bad.append(
                f"commit_send(clean conn) raised {type(result).__name__}: {result}; a terminus that "
                f"does only the commit must return a CommitOk by value, never raise"
            )
        else:
            if not _is_commit_ok(result):
                bad.append(
                    f"commit_send(clean conn) -> {result!r}, expected a CommitOk with ok true (the "
                    f"success arm of the one owned commit)"
                )
            if conn.in_transaction:
                bad.append(
                    "commit_send(clean conn) did not close the transaction it was asked to commit: a "
                    "clean commit closes the one owned transaction"
                )
            outcome, count = _delivery_rows(conn)
            if outcome == "query_error":
                bad.append(
                    f"commit_send(clean conn): could not read alert_deliveries to prove the row was "
                    f"durably committed: {type(count).__name__}: {count}"
                )
            elif count != 1:
                bad.append(
                    f"commit_send(clean conn) committed {count} alert_deliveries row(s), expected 1: "
                    f"the uncommitted row must be durably committed by commit_send, not left in flight"
                )
    finally:
        conn.close()

    # --- Case (b): the failed arm. A connection whose commit() raises a real sqlite3.OperationalError.
    # commit_send must catch the driver error at its own boundary and return a CommitFailed carrying the
    # reason in detail, and it must NOT raise and NOT return a CommitOk.
    failing = _FailingCommitConnection()
    try:
        kind, result = _call(failing)
        if kind == "raised":
            bad.append(
                f"commit_send(failing conn) raised {type(result).__name__}: {result}; a terminus "
                f"catches the driver error at its boundary and returns a CommitFailed by value, never "
                f"raising"
            )
        elif _is_commit_ok(result):
            bad.append(
                f"commit_send(failing conn) -> {result!r}, expected a CommitFailed: a commit the driver "
                f"refuses is the failure arm, not a CommitOk"
            )
        elif not _is_commit_failed_shape(result):
            bad.append(
                f"commit_send(failing conn) -> {result!r}, expected a CommitFailed carrying the driver "
                f"reason as a non-empty detail string"
            )
        else:
            detail = _detail(result)
            if failing.reason not in detail:
                bad.append(
                    f"commit_send(failing conn) CommitFailed.detail -> {detail!r}, expected to carry "
                    f"the driver reason {failing.reason!r} (the database error string)"
                )
    finally:
        failing.close()

    return bad


if __name__ == "__main__":
    failures = probe_commit_send()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
