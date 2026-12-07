# scenario: commit_send
# inherits: hd=python/honest-alerts/honest-alerts.hd::commit_send -> feature=specs/features/honest-alerts.feature::commit_send
"""commit_send commits and reports by value. It does not roll back; run_send does (section 6.1)."""

import sqlite3

from honest_alerts import commit_send
from tx_harness import *

class _Recorder:
    """Delegates to a real connection holding an open transaction; records commit, rollback and execute."""

    def __init__(self, mode, fails):
        self.raw = sqlite3.connect(":memory:")
        self.raw.execute("BEGIN")
        self.autocommit = mode
        self.fails = fails
        self.calls = []

    def commit(self):
        self.calls.append("commit()")
        if self.fails:
            raise sqlite3.OperationalError("disk I/O error at commit")
        self.raw.commit()

    def rollback(self):
        self.calls.append("rollback()")
        self.raw.rollback()

    def execute(self, statement):
        self.calls.append(statement)
        return self.raw.execute(statement)


# (name, autocommit value, commit raises, expected result, expected calls)
_CASES = [
    ("legacy clean", -1, False, {"ok": True}, ["commit()"]),
    ("autocommit=False clean", False, False, {"ok": True}, ["commit()"]),
    ("autocommit=True clean", True, False, {"ok": True}, ["COMMIT"]),
    ("legacy commit raises", -1, True, {"detail": "disk I/O error at commit"}, ["commit()"]),
]


def probe_commit_send():
    """One commit operation chosen by mode, CommitOk or CommitFailed by value, never a rollback."""
    bad = []
    for name, mode, fails, wanted, calls in _CASES:
        conn = _Recorder(mode, fails)
        result, raised = attempt(commit_send, conn)
        expect(bad, name, "raise", raised, None)
        expect(bad, name, "result", result, wanted)
        expect(bad, name, "calls", conn.calls, calls)
        expect(bad, name, "transaction still open", conn.raw.in_transaction, fails)
        conn.raw.close()
    return bad


if __name__ == "__main__":
    failures = probe_commit_send()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
