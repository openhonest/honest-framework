# scenario: write_report leaves an existing target readable and writable by its owner only
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_report -> feature=specs/features/honest-mutation.feature::write_report leaves an existing target readable and writable by its owner only -> test=python/honest-mutation/conformance/probe_write_report_owner_only.py::probe_write_report_owner_only
"""write_report leaves an existing target readable and writable by its owner only."""

import os
import pathlib
import stat
import tempfile

from honest_mutation.report import write_report


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_write_report_owner_only():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        for mask in (0o000, 0o277):
            target = pathlib.Path(tmp, f"out{mask}.json")
            target.write_bytes(b"old\n")
            os.chmod(target, 0o644)
            previous = os.umask(mask)
            try:
                got = write_report(str(target), b"new\n")
            finally:
                os.umask(previous)
            check(bad, f"umask {mask:o}", (got["written"], oct(stat.S_IMODE(target.stat().st_mode))), (True, "0o600"))
    return bad
