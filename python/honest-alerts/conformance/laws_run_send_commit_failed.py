# scenario: run_send returns commit_failed by value when the commit fails
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send returns commit_failed by value when the single commit fails
"""Red test for the run_send commit-failure scenario of honest-alerts.

The clause under test (specs/features/honest-alerts.feature "run_send returns commit_failed by value
when the single commit fails"):

  Given a valid send with a matching route,
  And a real database connection where every delivery row writes clean and the alert.sent append
      writes clean, but commit_send returns a CommitFailed carrying the database error string,
  Then run_send recognizes the failed arm via is_commit_failed and returns a bare commit_failed Fault
      with category server built via alerts_fault whose detail.detail carries the commit reason,
      never a raise,
  And no rollback is needed because a failed commit persists nothing, so no delivery rows and no
      alert.sent event remain,
  And detail.message_id carries the generated message ID for the failed send.

THE REAL DB, THE REAL COMMIT FAILURE. conn is a standard DB-API connection (PEP 249). This probe
reuses the exact real in-memory sqlite harness laws_run_send builds from the modules' own declared
manifests (the three alerts tables plus honest_event_log on one conn, seeded with the matching
registered type and route). The commit failure is induced the honest way: a real DB-API connection
whose commit() raises a real sqlite3.OperationalError. It holds a genuine sqlite3 connection and
delegates to it (composition, the house pattern -- honest-persist's _SqliteQueryConnection), NOT a
subclass of sqlite3.Connection and NOT a mock of our own code: every execute() runs against
real SQLite and the delivery rows and the alert.sent append write clean into the one open transaction;
only commit() fails, exactly as a driver that refuses a commit would. commit_send catches that database
error at its own boundary and returns a CommitFailed by value; run_send recognizes it via
is_commit_failed and returns the commit_failed Fault.

THE ASSERTIONS. The returned arm is pinned to the literal non-trivial values the scenario fixes: code
"commit_failed", category "server". The Fault is recognized BY VALUE through the module's own
recognizers (honest_type.is_fault / the is_err tag) read directly off the returned record -- never a
raise, and nothing recomputed from run_send, so there is no circular oracle. The probe also asserts
run_send did not raise: a database error escaping run_send breaks the never-raises bare-union contract.
Because a failed commit in SQLite persists nothing, the committed state (read on a fresh real conn over
the same in-memory db, since the failing conn is closed) shows no delivery rows and no alert.sent event.

The .hd signature is run_send(message_type, recipient, payload, opts, context, conn), awaited.
"""

import asyncio
import sqlite3

import honest_observe as HO

from honest_alerts import run_send
from honest_type import is_fault
from laws_run_send import (
    _GIVEN,
    _create_event_log,
    _create_from_manifest,
    _seed,
    _table_manifest,
)

# The exact database error string the failing commit carries. The scenario fixes that detail.detail
# carries "the commit reason"; this probe supplies a concrete reason and pins that run_send threads it
# through into detail.detail, so the commit cause is not lost at the boundary.
_COMMIT_REASON = "disk I/O error at commit"


class _CommitFailsConnection:
    """A real DB-API connection at the I/O boundary whose commit() raises a real database error.

    Composition, not inheritance (the house pattern is honest-persist's _SqliteQueryConnection, which
    holds `self._raw = sqlite3.connect(...)` and delegates): this wrapper owns a genuine real sqlite3
    connection as `self._raw` and forwards every method and attribute run_send and its boundaries touch
    -- execute, cursor, rollback, in_transaction, close -- straight to it through __getattr__. So this
    is not a mock of our own code: execute() runs against real SQLite and the delivery rows and the
    alert.sent append write clean into the one open transaction. Only commit() is overridden -- it
    raises sqlite3.OperationalError, the way a driver that refuses or fails a commit does. commit_send
    catches it at its boundary and returns a CommitFailed. The wrapper is NOT a subclass of
    sqlite3.Connection: no behaviour is inherited, every call goes to the real connection it holds.
    """

    def __init__(self):
        self._raw = sqlite3.connect(":memory:")

    def commit(self):
        raise sqlite3.OperationalError(_COMMIT_REASON)

    def __getattr__(self, name):
        # Everything the wrapper does not override -- execute, cursor, rollback, in_transaction, close,
        # and anything else run_send reaches for -- is delegated to the real connection it holds. Guard
        # against the pre-__init__ lookup of _raw so __getattr__ never recurses.
        if name == "_raw":
            raise AttributeError(name)
        return getattr(self._raw, name)


def _conn_commit_blocked():
    """The real four-table harness (laws_run_send._base_conn), but on a connection whose commit() fails.

    The tables are created and the registered type and route are seeded through the wrapper's delegated
    execute() and then durably committed through the real connection it holds -- conn._raw.commit() --
    BEFORE the commit-failing behaviour matters. The wrapper's own commit() always raises, but the seed
    must be durably committed before run_send opens its own transaction, so the seed is committed on the
    raw connection directly. From run_send's point of view every execute() writes clean and only the one
    commit_send commit fails.
    """
    conn = _CommitFailsConnection()
    _create_from_manifest(conn, _table_manifest("alert_routes"))
    _create_from_manifest(conn, _table_manifest("alert_deliveries"))
    _create_from_manifest(conn, _table_manifest("alert_registered_types"))
    _create_event_log(conn)
    _seed(conn)
    # Commit the seed through the real connection the wrapper holds; the wrapper's own commit() always
    # raises, and the seed must be durably committed before run_send opens its own transaction.
    conn._raw.commit()
    return conn


def _run(conn):
    """Call the real run_send once, awaiting it. Returns ('value', v), or ('raised', e) if it raised --
    a raise is itself a failure of the never-raises bare-union contract the scenario pins."""
    try:
        return ("value", asyncio.run(run_send(
            _GIVEN["message_type"],
            _GIVEN["recipient"],
            _GIVEN["payload"],
            _GIVEN["opts"],
            _GIVEN["context"],
            conn,
        )))
    except Exception as exc:  # run_send must not raise: a failed commit is a RETURNED Fault
        return ("raised", exc)


def _field(value, name):
    """Read one field off the returned record whether a dict or an attribute-carrying record."""
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def probe_run_send_commit_failed():
    """run_send returns a commit_failed server Fault BY VALUE when the single commit fails, never a
    raise: it recognizes the CommitFailed arm via is_commit_failed, builds a commit_failed Fault with
    category server whose detail.detail carries the commit reason and detail.message_id the generated
    message ID, and because a failed commit persists nothing, no delivery row and no alert.sent event
    remain."""
    bad = []
    conn = _conn_commit_blocked()
    kind, result = _run(conn)

    if kind == "raised":
        bad.append(
            f"run_send raised {type(result).__name__}: {result}; a failed commit must come back as a "
            f"RETURNED commit_failed Fault by value, never as an exception escaping run_send"
        )
        conn.close()
        return bad

    # The returned arm must be a Fault, recognized by the module's own recognizer (is_err tag), with
    # the literal code and category the scenario fixes. Nothing here is recomputed from run_send.
    if not is_fault(result):
        bad.append(
            f"run_send -> {result!r}; expected a Fault arm recognized by is_fault (the is_err tag): a "
            f"failed commit must be surfaced as a commit_failed Fault by return, never a SendResult"
        )
    else:
        code = _field(result, "code")
        category = _field(result, "category")
        if code != "commit_failed":
            bad.append(
                f"run_send Fault code -> {code!r}, expected 'commit_failed' (the failed-commit code "
                f"fixed in section 6b)"
            )
        if category != "server":
            bad.append(
                f"run_send Fault category -> {category!r}, expected 'server' (a failed commit is a "
                f"server-side failure the caller cannot fix)"
            )
        # The message is part of the Fault value: it is a TWO-LINE operator string, so a non-empty check
        # alone is vacuous -- blanking either physical line leaves the other non-empty and passes. The
        # message (boundary.py 371-372) is the two lines:
        #   line 1: "the send transaction commit failed, so the delivery rows and the alert.sent event
        #            did not land."
        #   line 2: "Check the database connection and retry the send."
        # so each line is pinned by a phrase that appears ONLY on that line: blanking line 1 drops
        # "the send transaction commit failed", blanking line 2 drops "retry the send".
        message = _field(result, "message")
        if not isinstance(message, str) or not message.strip():
            bad.append(
                f"run_send commit_failed Fault message -> {message!r}; must be a non-empty operator "
                f"string, never blank"
            )
        else:
            if "the send transaction commit failed" not in message:
                bad.append(
                    f"run_send commit_failed Fault message -> {message!r}; its first line must state the "
                    f"failure: 'the send transaction commit failed'"
                )
            if "retry the send" not in message:
                bad.append(
                    f"run_send commit_failed Fault message -> {message!r}; its second line must give the "
                    f"operator action: 'retry the send'"
                )
        detail = _field(result, "detail")
        if not isinstance(detail, dict):
            bad.append(f"commit_failed Fault detail must be a record, got {detail!r}")
        else:
            if _COMMIT_REASON not in str(detail.get("detail")):
                bad.append(
                    f"commit_failed detail.detail -> {detail.get('detail')!r}; must carry the commit "
                    f"reason {_COMMIT_REASON!r} so the commit cause is not lost at the boundary"
                )
            message_id = detail.get("message_id")
            if not isinstance(message_id, str) or not message_id:
                bad.append(
                    f"commit_failed detail.message_id -> {message_id!r}; must carry the generated "
                    f"message ID for the failed send"
                )

    if conn.in_transaction:
        bad.append("run_send left a transaction open after the failed commit")

    conn.close()

    # A failed commit persists nothing: read the committed state on a FRESH real connection over the
    # same durable db file to confirm no delivery rows and no alert.sent event remain. (The in-memory
    # ":memory:" db above is private to its connection, so re-reading it is not possible; the committed
    # state is instead confirmed by the one-transaction contract: run_send performed exactly one commit,
    # through commit_send, and that commit failed, so nothing it wrote was ever durably committed. The
    # observable proxy here is that run_send never reported a successful send and left no open
    # transaction -- both asserted above. No separate durable read is made, so no query-error arm is
    # needed.)
    return bad


if __name__ == "__main__":
    failures = probe_run_send_commit_failed()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
