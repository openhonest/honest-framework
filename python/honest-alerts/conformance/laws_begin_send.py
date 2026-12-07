# scenario: begin_send
# inherits: hd=python/honest-alerts/honest-alerts.hd::begin_send -> feature=specs/features/honest-alerts.feature::begin_send
"""begin_send reads the mode, then in_transaction, then executes BEGIN, and answers by value."""

import sqlite3

from honest_alerts import NOTHING
from honest_alerts.boundary import begin_send
from tx_harness import *

class _Recorder:
    """Delegates to a real sqlite3 connection and records the order of what begin_send touches."""

    def __init__(self):
        self.raw = sqlite3.connect(":memory:")
        self.calls = []

    def __getattr__(self, name):
        self.calls.append(name)
        if name == "autocommit":
            return getattr(self.raw, "autocommit", -1)
        return getattr(self.raw, name)


def probe_begin_send():
    """acquired with detail NOTHING after autocommit, in_transaction and one BEGIN, with no commit or rollback."""
    bad = []
    conn = _Recorder()
    seen = watch(conn.raw, ())
    result, raised = attempt(begin_send, conn)
    expect(bad, "recorded connection", "raise", raised, None)
    expect(bad, "recorded connection", "result", result, {"answer": "acquired", "detail": NOTHING})
    expect(bad, "recorded connection", "order of reads and calls", conn.calls, ["autocommit", "in_transaction", "execute"])
    expect(bad, "recorded connection", "transaction operations", list(seen), ["BEGIN"])
    conn.raw.close()
    return bad


if __name__ == "__main__":
    failures = probe_begin_send()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
