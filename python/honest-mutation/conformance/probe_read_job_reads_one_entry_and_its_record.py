# scenario: read_job reads one job entry and its record without changing them
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_job -> feature=specs/features/honest-mutation.feature::read_job reads one job entry and its record without changing them -> test=python/honest-mutation/conformance/probe_read_job_reads_one_entry_and_its_record.py::probe_read_job_reads_one_entry_and_its_record
"""read_job reads one job entry and its record without changing them."""

import json
import os
import pathlib
import tempfile

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def snapshot(root):
    return sorted((str(p.relative_to(root)), p.is_symlink(), p.read_bytes() if p.is_file() and not p.is_symlink() else None, p.lstat().st_mtime_ns) for p in pathlib.Path(root).rglob("*"))


def probe_read_job_reads_one_entry_and_its_record():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        jobs = root / "jobs"
        jobs.mkdir()
        here = jobs / "job-00000001"
        here.mkdir()
        found = os.lstat(here)
        identity = f"{found.st_dev}:{found.st_ino}"
        for label, record, expect in (
                ("valid record", json.dumps({"directory": str(here), "identity": identity}).encode(), {"directory": str(here), "identity": identity}),
                ("not JSON", b"{not json", None), ("identity is not text", json.dumps({"directory": str(here), "identity": 5}).encode(), None),
                ("directory is not text", json.dumps({"directory": 5, "identity": identity}).encode(), None), ("a list", b"[]", None)):
            pathlib.Path(f"{here}.owner").write_bytes(record)
            before = snapshot(root)
            got = unit.read_job({"directory": str(here)})
            check(bad, f"present directory, {label}: entry", got["entry"], {"present": True, "is_directory": True, "owner": found.st_uid, "identity": identity})
            check(bad, f"present directory, {label}: record present", got["record_present"], True)
            check(bad, f"present directory, {label}: record", got["record"], expect)
            check(bad, f"present directory, {label}: nothing changed", snapshot(root), before)
        pathlib.Path(f"{here}.owner").unlink()
        got = unit.read_job({"directory": str(here)})
        check(bad, "no record", (got["record_present"], got["record"]), (False, None))
        target = jobs / "elsewhere.json"
        target.write_text(json.dumps({"directory": str(here), "identity": identity}))
        os.symlink(target, f"{here}.owner")
        got = unit.read_job({"directory": str(here)})
        check(bad, "a link in place of the record is present and not read", (got["record_present"], got["record"]), (True, None))
        gone = jobs / "job-00000002"
        got = unit.read_job({"directory": str(gone)})
        check(bad, "absent directory", got["entry"], {"present": False, "is_directory": False, "owner": None, "identity": None})
        check(bad, "absent directory, absent record", (got["record_present"], got["record"]), (False, None))
        pathlib.Path(f"{gone}.owner").write_text(json.dumps({"directory": str(gone), "identity": "1:2"}))
        got = unit.read_job({"directory": str(gone)})
        check(bad, "absent directory, valid record", (got["entry"]["present"], got["record"]), (False, {"directory": str(gone), "identity": "1:2"}))
        linked = jobs / "job-00000003"
        os.symlink(here, linked)
        got = unit.read_job({"directory": str(linked)})
        check(bad, "a link to a directory is an entry that is not a directory", (got["entry"]["present"], got["entry"]["is_directory"]), (True, False))
        plain = jobs / "job-00000004"
        plain.write_text("x")
        check(bad, "a file is not a directory", unit.read_job({"directory": str(plain)})["entry"]["is_directory"], False)
        sealed = root / "sealed"
        sealed.mkdir()
        inner = sealed / "job-00000005"
        inner.mkdir()
        sealed.chmod(0)
        try:
            got = unit.read_job({"directory": str(inner)})
        finally:
            sealed.chmod(0o700)
        check(bad, "an entry that cannot be read is NOTHING", got["entry"], None)
    return bad
