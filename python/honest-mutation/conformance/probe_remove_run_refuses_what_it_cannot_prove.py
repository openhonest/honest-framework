# scenario: remove_run refuses what it cannot prove before it removes anything
# inherits: hd=python/honest-mutation/honest-mutation.hd::remove_run -> feature=specs/features/honest-mutation.feature::remove_run refuses what it cannot prove before it removes anything
"""remove_run refuses what it cannot prove before it removes anything."""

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


def probe_remove_run_refuses_what_it_cannot_prove():
    bad = canonical()
    attempted = []
    removals = ("os.remove", "os.rmdir", "shutil.rmtree")
    watching = []
    sys.addaudithook(lambda event, args: attempted.append((event, args[0])) if watching and event in removals else None)

    def refused(label, tmp, cluster):
        before = snapshot(tmp)
        attempted.clear()
        watching.append(True)
        answer = unit.remove_run(cluster)
        watching.clear()
        check(bad, label, [answer, attempted, snapshot(tmp) == before], [False, [], True])

    def keep(path):
        os.makedirs(path, exist_ok=True)
        open(os.path.join(path, "keep"), "w").write("keep")

    with tempfile.TemporaryDirectory() as tmp:
        base = os.path.dirname(campaign(tmp, "00000000")["directory"])
        c = campaign(tmp, "11111111", make=False)
        keep(c["directory"])
        unit.make_run_directories(c)
        refused("existed before the run", tmp, c)
        c = campaign(tmp, "22222222")
        os.rename(c["directory"], c["directory"] + ".moved")
        keep(c["directory"])
        refused("replaced after it was made", tmp, c)
        c = campaign(tmp, "33333333")
        os.rename(c["directory"], c["directory"] + ".moved")
        os.symlink(c["directory"] + ".moved", c["directory"])
        refused("a link to the made directory", tmp, c)
        c = campaign(tmp, "44444444")
        refused("deeper than the base", tmp, {**c, "directory": c["directory"] + "/s"})
        keep(os.path.realpath(tmp) + f"/{os.getpid()}-55555555")
        refused("outside the base", tmp, {**c, "directory": os.path.realpath(tmp) + f"/{os.getpid()}-55555555"})
        keep(f"{base}/1-66666666")
        refused("another process's run", tmp, {**c, "directory": f"{base}/1-66666666"})
        refused("the base itself", tmp, {**c, "directory": base})
        os.chmod(base, 0o755)
        refused("base of the wrong mode", tmp, c)
        os.chmod(base, 0o700)
        held = json.load(open(c["directory"] + ".owner"))
        open(c["directory"] + ".owner", "w").write(json.dumps({**held, "directory": base}))
        refused("record naming another directory", tmp, c)
        progress = unit.advance_cluster_stop(unit.begin_cluster_stop(c), unit.effect_answer(True))
        check(bad, "asks for removal", progress["step"], "remove_run")
        progress = unit.advance_cluster_stop(progress, unit.effect_answer(unit.remove_run(c)))
        check(bad, "then the notice", progress["step"], "print_retained")
        written = io.StringIO()
        with contextlib.redirect_stderr(written):
            unit.print_retained(progress["cluster"])
        d = c["directory"]
        check(bad, "notice", written.getvalue(), f"mutate: PostgreSQL cluster cleanup is incomplete: run directory {d} and owner record {d}.owner are kept. Stop any server on {d}/data, remove the directory, then the record.\n")
    return bad
