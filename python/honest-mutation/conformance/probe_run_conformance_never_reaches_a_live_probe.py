# scenario: run_inventory never reaches a live probe
# inherits: hd=python/honest-mutation/honest-mutation-conformance.hd::run_inventory -> feature=specs/features/honest-mutation-conformance.feature::run_inventory never reaches a live probe
"""run_inventory never reaches a live probe."""

import os
import tempfile

from _support import LIVE, canonical, check, runner


def probe_run_conformance_never_reaches_a_live_probe():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        case = os.path.realpath(tmp)
        marker = f"{case}/marker"
        live = {LIVE[0]: f"open({marker!r}, 'w')\ndef {LIVE[0]}():\n    open({marker!r}, 'w')\n    return []\n"}
        done = runner(bad, case, {"probe_a": "return []"}, ["probe_a"], [], live)
        if done:
            check(bad, "synthetic pass", done.returncode, 0)
        for arguments in (["--live"], [LIVE[0]]):
            done = runner(bad, case, {"probe_a": "return []"}, ["probe_a"], arguments, live)
            if done:
                check(bad, f"argument {arguments} exit status", done.returncode, 2)
        done = runner(bad, case, {"probe_a": "return []"}, ["probe_a", LIVE[0]], [], live)
        if done:
            check(bad, "a listed live probe is a fault", done.returncode, 1)
        check(bad, "live probe never ran", os.path.exists(marker), False)
    return bad
