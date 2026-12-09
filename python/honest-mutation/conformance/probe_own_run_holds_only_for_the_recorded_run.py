# scenario: own_run holds only for the run this process recorded
# inherits: hd=python/honest-mutation/honest-mutation.hd::own_run -> feature=specs/features/honest-mutation.feature::own_run holds only for the run this process recorded -> test=python/honest-mutation/conformance/probe_own_run_holds_only_for_the_recorded_run.py::probe_own_run_holds_only_for_the_recorded_run
"""own_run holds only for the run this process recorded."""

import honest_mutation.run as unit
from _support import canonical, check

DIRECTORY = "/a/honest-mutation-501/77-0a1b2c3d"
OWN = {"is_directory": True, "owner": 501, "mode": 0o700}
PARENT = {"resolved": "/a", "entry": OWN, "target": OWN, "target_identity": "1:2", "resolved_identity": "1:2", "ancestors": [{"is_directory": True, "owner": 0, "mode": 0o755}]}
ENTRY = {"present": True, "is_directory": True, "owner": 501, "identity": "1:9"}
RECORD = {"pid": 77, "directory": DIRECTORY, "identity": "1:9"}
SEEN = {"uid": 501, "pid": 77, "parent": PARENT, "base": OWN, "entry": ENTRY, "record_present": True, "record": RECORD, "job_entries": []}


def probe_own_run_holds_only_for_the_recorded_run():
    bad = canonical()
    check(bad, "own run", unit.own_run(DIRECTORY, SEEN), True)
    gone = {"present": False, "is_directory": False, "owner": None, "identity": None}
    refused = {
        "run not located: unverified parent": {"parent": None}, "run not located: base mode": {"base": {**OWN, "mode": 0o755}}, "run not located: another process": {"pid": 78},
        "entry absent": {"entry": gone}, "entry unreadable": {"entry": None}, "entry is not a directory": {"entry": {**ENTRY, "is_directory": False}},
        "entry of another user": {"entry": {**ENTRY, "owner": 502}}, "entry replaced": {"entry": {**ENTRY, "identity": "1:10"}},
        "record absent": {"record_present": False, "record": None}, "record unreadable": {"record": None},
        "record of another process": {"record": {**RECORD, "pid": 78}}, "record of another directory": {"record": {**RECORD, "directory": DIRECTORY + "x"}},
        "record of another identity": {"record": {**RECORD, "identity": "1:10"}}, "record without an identity": {"record": {**RECORD, "identity": None}},
    }
    for label, change in refused.items():
        check(bad, label, unit.own_run(DIRECTORY, {**SEEN, **change}), False)
    check(bad, "a job entry remains but is not this function's concern", unit.own_run(DIRECTORY, {**SEEN, "job_entries": ["job-89abcdef"]}), True)
    return bad
