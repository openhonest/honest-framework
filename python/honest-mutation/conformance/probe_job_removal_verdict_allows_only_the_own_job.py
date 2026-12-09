# scenario: job_removal_verdict allows a removal only for the run's own unchanged job directory
# inherits: hd=python/honest-mutation/honest-mutation.hd::job_removal_verdict -> feature=specs/features/honest-mutation.feature::job_removal_verdict allows a removal only for the run's own unchanged job directory
"""job_removal_verdict allows a removal only for the run's own unchanged job directory."""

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

TOKENS = {"name": "0123456789abcdef", "password": "5e" * 16, "directory": "89abcdef"}


def job(cluster, token="89abcdef", make=True):
    fixture = unit.begin_fixture_prepare(cluster, {**TOKENS, "directory": token})["fixture"]
    if make:
        unit.make_job_directory(fixture)
    return fixture


def keep(path):
    os.makedirs(path, exist_ok=True)
    open(os.path.join(path, "keep"), "w").write("keep")


def probe_job_removal_verdict_allows_only_the_own_job():
    bad = canonical()
    run = "/a/honest-mutation-501/77-0a1b2c3d"
    directory = run + "/job-89abcdef"
    fixture = {"database": "d", "role": "r", "directory": directory, "target": "t"}
    own = {"is_directory": True, "owner": 501, "mode": 0o700}
    parent = {"resolved": "/a", "entry": own, "target": own, "target_identity": "1:2", "resolved_identity": "1:2", "ancestors": [{"is_directory": True, "owner": 0, "mode": 0o755}]}
    made = {"present": True, "is_directory": True, "owner": 501, "identity": "1:5"}
    run_seen = {"uid": 501, "pid": 77, "parent": parent, "base": own, "entry": made, "record_present": True, "record": {"pid": 77, "directory": run, "identity": "1:5"}, "job_entries": ["job-89abcdef", "job-89abcdef.owner"]}
    entry = {**made, "identity": "1:9"}
    record = {"directory": directory, "identity": "1:9"}
    seen = {"run": run_seen, "entry": entry, "record_present": True, "record": record}
    gone = {"present": False, "is_directory": False, "owner": None, "identity": None}
    verdict = getattr(unit, "job_removal_verdict", None)
    if verdict is None:
        return bad + ["job_removal_verdict is absent"]
    check(bad, "own job", verdict(fixture, seen), "delete")
    check(bad, "only the record", verdict(fixture, {**seen, "entry": gone}), "record_only")
    check(bad, "nothing left", verdict(fixture, {**seen, "entry": gone, "record_present": False, "record": None}), "record_only")
    refused = {
        "run of another process": {"run": {**run_seen, "pid": 78}}, "run replaced": {"run": {**run_seen, "entry": {**made, "identity": "1:6"}}},
        "run gone": {"run": {**run_seen, "entry": gone}}, "base mode": {"run": {**run_seen, "base": {**own, "mode": 0o755}}},
        "entry unreadable": {"entry": None}, "entry is a link": {"entry": {**entry, "is_directory": False}}, "entry owner": {"entry": {**entry, "owner": 502}},
        "entry replaced": {"entry": {**entry, "identity": "1:10"}}, "record absent": {"record_present": False, "record": None}, "record unreadable": {"record": None},
        "record of another directory": {"record": {**record, "directory": directory + "x"}},
    }
    for label, change in refused.items():
        check(bad, label, verdict(fixture, {**seen, **change}), "refuse")
    for path in (run, run + "/data", run + "/s", directory + "/inner", run + "/job-89abcde", run + "/job-89abcdef.owner", run + "/..", "/a/job-89abcdef"):
        named = {**seen, "record": {**record, "directory": path}}
        check(bad, path, verdict({**fixture, "directory": path}, named), "refuse")
    return bad
