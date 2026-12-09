# scenario: schedule_report runs every module and refuses persist before any database program
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report runs every module and refuses persist before any database program -> test=python/honest-mutation/conformance/probe_mutate_launcher_runs_every_module_and_refuses_persist_first.py::probe_mutate_launcher_runs_every_module_and_refuses_persist_first
"""schedule_report runs every module and refuses persist before any database program."""

import json
import os
import pathlib
import sys
import tempfile

from _launcher import LAUNCHER, host, module, workspace
from _support import STAND_IN, check

# The selectors of the all-module gate script.
EVERY = "auth state check errors features gherkin observe parse persist test type".split()
REFUSING = """def preflight(server_program, search_path):
    return {"code": "no_server_program", "advice": "synthetic: no verified local replication"}
def open_primary(*args):
    raise AssertionError("opened")
def close_primary(*args):
    raise AssertionError("closed")
"""
WRAPPER = """import os, runpy, sys
case, selectors = sys.argv[1], sys.argv[2].split()
sys.path.insert(0, case + "/honest-mutation/src")
import honest_mutation.run as unit
places, scheduler = unit.search_places, unit.schedule_report
unit.search_places = lambda listed: [place for place in places(listed) if place.startswith(case + os.sep)]
unit.schedule_report = lambda *args: scheduler(*args[:6], case + "/parent")
sys.argv = [case + "/mutate.py", *selectors]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def probe_mutate_launcher_runs_every_module_and_refuses_persist_first():
    if not LAUNCHER.is_file():
        return ["python/mutate.py is absent"]
    bad = []
    others = [name for name in EVERY if name != "persist"]
    cases = (("a refusing preflight", EVERY, REFUSING, 1), ("no replication fixture", EVERY, None, 1), ("control without persist", others, None, 0))
    for label, selectors, fixture, status in cases:
        with tempfile.TemporaryDirectory() as tmp:
            case = os.path.realpath(tmp)
            files = {}
            for name in EVERY:
                files |= module(name, "caught")
                suite = f"honest-{name}/conformance/run_conformance.py"
                files[suite] = files[suite].replace('log.write("run\\n")', f'log.write("{name}\\n")')
            files["honest-persist/conformance/replication_laws.json"] = '["a_law"]'
            if fixture is not None:
                files["honest-persist/conformance/replication_fixture.py"] = fixture
            workspace(case, files)
            os.mkdir(f"{case}/bin")
            os.mkdir(f"{case}/parent", 0o700)
            for name in ("initdb", "pg_ctl", "psql", "sync-server"):
                pathlib.Path(case, "bin", name).write_text(STAND_IN.replace("@PYTHON@", sys.executable))
                os.chmod(f"{case}/bin/{name}", 0o700)
            pathlib.Path(case, "events.jsonl").touch(mode=0o600)
            pathlib.Path(case, "plan.json").write_text(json.dumps({"events": f"{case}/events.jsonl", "rules": []}))
            done = host(["-c", WRAPPER, case, " ".join(selectors)], case, environment={"PATH": f"{case}/bin:/bin", "HONEST_SYNC_SERVER": f"{case}/bin/sync-server"})
            ran = sorted({e["name"] for e in map(json.loads, pathlib.Path(case, "events.jsonl").read_text().splitlines()) if e["event"] == "command"})
            log = pathlib.Path(case, "runs.log")
            check(bad, f"{label} status", done.returncode, status)
            check(bad, f"{label} database and server programs run", ran, [])
            check(bad, f"{label} run parent contents", os.listdir(f"{case}/parent"), [])
            check(bad, f"{label} modules whose suite ran", sorted(set(log.read_text().split())) if log.exists() else [], sorted(others))
    return bad
