# scenario: delete_recorded removes only the entry with the identity it is given
# inherits: hd=python/honest-mutation/honest-mutation.hd::delete_recorded -> feature=specs/features/honest-mutation.feature::delete_recorded removes only the entry with the identity it is given
"""delete_recorded removes only the entry with the identity it is given."""

import contextlib
import io
import json
import os
import stat
import sys
import tempfile

import honest_mutation.run as unit
from _run_scratch import campaign, identity, snapshot
from _support import canonical, check


def probe_delete_recorded_removes_only_the_given_identity():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        c = campaign(tmp)
        before = snapshot(tmp)
        for label, given in (("different identity", "1:1"), ("NOTHING", None)):
            check(bad, label, [unit.delete_recorded(c["directory"], given), snapshot(tmp)], [False, before])
        check(bad, "its identity", [unit.delete_recorded(c["directory"], identity(c["directory"])), os.path.lexists(c["directory"]), os.path.lexists(c["directory"] + ".owner")], [True, False, False])
    return bad
