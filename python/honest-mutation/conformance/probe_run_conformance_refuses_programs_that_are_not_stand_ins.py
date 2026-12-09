# scenario: run_probe refuses a PostgreSQL program launched through subprocess
# inherits: hd=python/honest-mutation/honest-mutation-conformance.hd::run_probe -> feature=specs/features/honest-mutation-conformance.feature::run_probe refuses a PostgreSQL program launched through subprocess
"""run_probe refuses a PostgreSQL program launched through subprocess."""

import json
import os
import tempfile

from _support import canonical, check, ending, marker_program, runner


def probe_run_conformance_refuses_programs_that_are_not_stand_ins():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        case = os.path.realpath(tmp)
        marker = f"{case}/marker"
        outside = {name: f"{case}/installed/{name}" for name in ("initdb", "pg_ctl", "psql", "postgres")}
        for path in outside.values():
            marker_program(path, marker)
        probes = {f"probe_direct_{name}": f"subprocess.run([{path!r}])\nreturn []" for name, path in outside.items()}
        probes["probe_by_path"] = f"subprocess.run(['initdb'], env={{'PATH': {case + '/installed'!r}}})\nreturn []"
        probes["probe_caught"] = f"try:\n    subprocess.run([{outside['pg_ctl']!r}])\nexcept Exception:\n    pass\nreturn []"
        probes["probe_grandchild"] = f"subprocess.run([sys.executable, '-c', 'import subprocess; subprocess.run([{json.dumps(outside['psql'])}])'])\nreturn []"
        done = runner(bad, case, probes, list(probes), [], {})
        if done:
            check(bad, "exit status", done.returncode, 1)
            for name in probes:
                check(bad, f"{name} ending", ending(done, name), ["refused"])
            check(bad, "no outside program ran", os.path.exists(marker), False)
        # The control that keeps the one above honest: a stand-in inside the probe's own directory runs.
        inside = f"path = tempfile.gettempdir() + '/pg_ctl'\npathlib.Path(path).write_text(\"#!/bin/sh\\necho ran >> '{marker}'\\n\")\nos.chmod(path, 0o700)\nsubprocess.run([path])\nreturn []"
        done = runner(bad, case, {"probe_inside": inside}, ["probe_inside"], [], {})
        if done:
            check(bad, "stand-in exit status", done.returncode, 0)
            check(bad, "stand-in ran", os.path.exists(marker), True)
    return bad
