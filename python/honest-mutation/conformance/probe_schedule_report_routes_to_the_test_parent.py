# scenario: schedule_report keeps every run file under the run parent it is handed
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report keeps every run file under the run parent it is handed
"""schedule_report keeps every run file under the run parent it is handed."""

import os
import pathlib
import tempfile

from _support import SCHEDULE, canonical, check, missing, scheduled


def probe_schedule_report_routes_to_the_test_parent():
    bad = canonical() + missing("schedule_report", SCHEDULE)
    if bad:
        return bad
    # The shared base is one this probe makes and owns, standing where a base derived from the temporary directory would go.
    with tempfile.TemporaryDirectory() as elsewhere:
        shared = pathlib.Path(os.path.realpath(elsewhere), f"honest-mutation-{os.geteuid()}")
        shared.mkdir(mode=0o700)
        check(bad, "the stand-in shared base is owned and private", (shared.stat().st_uid, shared.stat().st_mode & 0o777), (os.geteuid(), 0o700))
        before, kept = shared.stat().st_mtime_ns, os.environ.get("TMPDIR")
        os.environ["TMPDIR"] = str(shared.parent)
        try:
            seen = scheduled(bad, "verified parent", lambda parent: None)
        finally:
            os.environ.pop("TMPDIR") if kept is None else os.environ.__setitem__("TMPDIR", kept)
        if seen:
            check(bad, "stand-ins ran", seen["commands"], ["initdb", "pg_ctl", "psql"])
            check(bad, "base under the test parent, empty afterwards", seen["base_state"], (0o700, []))
            check(bad, "the base is the verified owned child, owned by the user", (sorted(set(seen["built"])), seen["base_owner"]), ([seen["base"]], os.geteuid()))
            check(bad, "make_base and read_base receive only the built base", seen["handed"], [seen["base"], seen["base"]])
            check(bad, "the record, the run directory and its removal are all inside that base", seen["worked"], {name: [seen["base"]] for name in ("write_owner_record", "make_run_directories", "delete_recorded")})
            check(bad, "shared base untouched", shared.stat().st_mtime_ns if shared.exists() else None, before)
            check(bad, "nothing under the system's shared base was asked for", seen["shared"], [])
    return bad
