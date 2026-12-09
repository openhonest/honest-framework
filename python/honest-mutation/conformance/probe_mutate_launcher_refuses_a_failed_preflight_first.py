# scenario: schedule_report refuses a failed preflight before it prepares the database cluster
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report refuses a failed preflight before it prepares the database cluster -> test=python/honest-mutation/conformance/probe_mutate_launcher_refuses_a_failed_preflight_first.py::probe_mutate_launcher_refuses_a_failed_preflight_first
"""schedule_report refuses a failed preflight before it prepares the database cluster."""

import json
import os
import pathlib
import sys
import tempfile

from _launcher import LAUNCHER, host, module, workspace
from _support import STAND_IN, check


def probe_mutate_launcher_refuses_a_failed_preflight_first():
    if not LAUNCHER.is_file():
        return ["python/mutate.py is absent"]
    bad = []
    fixture = """import pathlib
HERE = pathlib.Path(__file__).resolve().parent
def preflight(server_program, search_path):
    with open(HERE / "preflight.log", "a") as log:
        log.write("preflight\\n")
    return {"code": "server_missing", "advice": "synthetic refusal"}
def open_primary(*args):
    (HERE / "opened").touch()
def close_primary(*args):
    (HERE / "closed").touch()
"""
    usable = """def preflight(server_program, search_path):
    return None
def open_primary(law, directory, server_program, search_path):
    return {"code": "synthetic", "advice": "no primary"}
def close_primary(primary):
    return None
"""
    # The database programs are stand-ins, the search is cut to the case and the run parent is the case's own.
    wrapper = """import os, runpy, sys
case = sys.argv[1]
sys.path.insert(0, case + "/honest-mutation/src")
import honest_mutation.run as unit
places, scheduler = unit.search_places, unit.schedule_report
unit.search_places = lambda listed: [place for place in places(listed) if place.startswith(case + os.sep)]
unit.schedule_report = lambda *args: scheduler(*args[:6], case + "/parent")
sys.argv = [case + "/mutate.py", "persist"]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
    for label, laws, preflights in (("preflight fault", '["a_law"]', 1), ("unreadable law list", "not json", 0), ("control with a usable list and fixture", '["a_law"]', 0)):
        with tempfile.TemporaryDirectory() as tmp:
            case = os.path.realpath(tmp)
            files = {**module("persist", "caught"), "honest-persist/conformance/replication_fixture.py": usable if label.startswith("control") else fixture}
            files |= {"honest-persist/conformance/replication_laws.json": laws}
            workspace(case, files)
            os.mkdir(f"{case}/bin")
            os.mkdir(f"{case}/parent", 0o700)
            for name in ("initdb", "pg_ctl", "psql"):
                pathlib.Path(case, "bin", name).write_text(STAND_IN.replace("@PYTHON@", sys.executable))
                os.chmod(f"{case}/bin/{name}", 0o700)
            pathlib.Path(case, "events.jsonl").touch(mode=0o600)
            pathlib.Path(case, "plan.json").write_text(json.dumps({"events": f"{case}/events.jsonl", "rules": []}))
            done = host(["-c", wrapper, case], case, environment={"PATH": f"{case}/bin:/bin"})
            ran = sorted({e["name"] for e in map(json.loads, pathlib.Path(case, "events.jsonl").read_text().splitlines()) if e["event"] == "command"})
            if label.startswith("control"):
                check(bad, f"{label}: the stand-ins do run when nothing refuses", (done.returncode, ran), (1, ["initdb", "pg_ctl", "psql"]))
                continue
            log = pathlib.Path(case, "honest-persist/conformance/preflight.log")
            check(bad, f"{label} status", done.returncode, 1)
            check(bad, f"{label} preflight calls", len(log.read_text().split()) if log.exists() else 0, preflights)
            check(bad, f"{label} cluster programs run", ran, [])
            check(bad, f"{label} run parent contents", os.listdir(f"{case}/parent"), [])
            check(bad, f"{label} primary opened", pathlib.Path(case, "honest-persist/conformance/opened").exists(), False)
            check(bad, f"{label} suite ran", pathlib.Path(case, "runs.log").exists(), False)
    return bad
