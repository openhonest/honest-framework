# scenario: run_inventory runs no probe when the inventory is faulty
# inherits: hd=python/honest-mutation/honest-mutation-conformance.hd::run_inventory -> feature=specs/features/honest-mutation-conformance.feature::run_inventory runs no probe when the inventory is faulty
"""run_inventory runs no probe when the inventory is faulty."""

import os
import tempfile

from _support import canonical, check, ending, runner


def probe_run_conformance_inventory_is_closed():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        case = os.path.realpath(tmp)
        marker = f"{case}/marker"
        body = f"open({marker!r}, 'w')\nreturn []"
        for label, probes, listed in [("unlisted file", {"probe_a": body, "probe_b": body}, ["probe_a"]), ("missing file", {"probe_a": body}, ["probe_a", "probe_b"]),
                                      ("repeated line", {"probe_a": body}, ["probe_a", "probe_a"]), ("empty list", {}, [])]:
            done = runner(bad, case, probes, listed, [], {})
            if done:
                check(bad, f"{label} exit status", done.returncode, 1)
        check(bad, "no probe ran with a faulty inventory", os.path.exists(marker), False)
        done = runner(bad, case, {"probe_a": "return ['difference']"}, ["probe_a"], [], {})
        if done:
            check(bad, "a failing probe", (done.returncode, ending(done, "probe_a")), (1, ["failed"]))
    return bad
