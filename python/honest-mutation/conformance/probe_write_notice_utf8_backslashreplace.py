# scenario: write_notice encodes the line as UTF-8 with backslashreplace whatever stderr uses
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_notice -> feature=specs/features/honest-mutation.feature::write_notice encodes the line as UTF-8 with backslashreplace whatever stderr uses -> test=python/honest-mutation/conformance/probe_write_notice_utf8_backslashreplace.py::probe_write_notice_utf8_backslashreplace
"""write_notice encodes the line as UTF-8 with backslashreplace whatever stderr uses."""

import honest_mutation.report as mutate_report
import os
import subprocess
import sys


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


# The child is handed the source this process loaded. A plain import there would load the source on disk.
# Its stderr is a real object over descriptor 2, which is a pipe, with encoding ascii and handler strict.
# The interpreter's own stderr always uses backslashreplace, so the child builds the strict one itself.
CHILD = r"""
import io, sys, types
_loaded = types.ModuleType("honest_mutation.report")
_loaded.__file__ = sys.argv[2]
sys.modules["honest_mutation.report"] = _loaded
exec(compile(sys.argv[1], _loaded.__file__, "exec"), _loaded.__dict__)
sys.stderr = io.TextIOWrapper(io.FileIO(2, "w", closefd=False), encoding="ascii", errors="strict")
print(sys.stderr.encoding, sys.stderr.errors, sys.stderr.fileno())
try:
    print(_loaded.write_notice({"problem": "write_failed", "remedy": "caf\u00e9 \udcff"}))
except Exception as error:
    print("raised", type(error).__name__)
"""

EXPECTED_BYTES = b"mutate: report not written: write_failed: caf\xc3\xa9 \\udcff\n"


def probe_write_notice_utf8_backslashreplace():
    bad = []
    spec = mutate_report.__spec__
    here = os.pathsep.join(p for p in sys.path if p)
    env = {**os.environ, "PYTHONPATH": here, "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, "-c", CHILD, spec.loader.get_source(spec.name), mutate_report.__file__], capture_output=True, env=env, timeout=60)
    check(bad, "exit", done.returncode, 0)
    check(bad, "stream and answer", done.stdout.decode("ascii").splitlines(), ["ascii strict 2", "{'written': True, 'fault': None}"])
    check(bad, "descriptor bytes", done.stderr, EXPECTED_BYTES)
    return bad
