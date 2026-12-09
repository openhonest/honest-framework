# scenario: run_probe proves which package ran
# inherits: hd=python/honest-mutation/honest-mutation-conformance.hd::run_probe -> feature=specs/features/honest-mutation-conformance.feature::run_probe proves which package ran
"""run_probe proves which package ran."""

import os
import shutil
import tempfile

import honest_mutation.run as unit
from _support import SRC, canonical, check, ending, runner


def probe_run_conformance_requires_the_package_under_test():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        case = os.path.realpath(tmp)
        shutil.copytree(SRC / "honest_mutation", f"{case}/elsewhere/honest_mutation")
        own = f"import honest_mutation.run as unit\nreturn [] if os.path.realpath(unit.__file__) == {case + '/pkg/src/honest_mutation/run.py'!r} else [unit.__file__]"
        done = runner(bad, case, {"probe_own": own}, ["probe_own"], [], {})
        if done:
            check(bad, "own package exit status", done.returncode, 0)
        foreign = f"sys.path.insert(0, {case + '/elsewhere'!r})\nimport honest_mutation.run\nreturn []"
        done = runner(bad, case, {"probe_foreign": foreign}, ["probe_foreign"], [], {})
        if done:
            check(bad, "foreign exit status", done.returncode, 1)
            check(bad, "foreign ending", ending(done, "probe_foreign"), ["foreign_import"])
    return bad
