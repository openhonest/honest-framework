# scenario: schedule_report refuses persist when its replication metadata or fixture is unusable
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report refuses persist when its replication metadata or fixture is unusable -> test=python/honest-mutation/conformance/probe_mutate_launcher_refuses_persist_without_usable_metadata.py::probe_mutate_launcher_refuses_persist_without_usable_metadata
"""schedule_report refuses persist when its replication metadata or fixture is unusable."""

import json
import os
import pathlib
import sys
import tempfile

from _launcher import LAUNCHER, host, module, workspace
from _support import STAND_IN, check

# The selectors of the all-module gate script.
EVERY = "auth state check errors features gherkin observe parse persist test type".split()
# A fixture that leaves a mark when it is executed, and passes its preflight.
FIXTURE = """import pathlib
pathlib.Path(__file__).with_name("executed").touch()
def preflight(server_program, search_path):
    return None
def open_primary(law, directory, server_program, search_path):
    return {"code": "synthetic", "advice": "no primary"}
def close_primary(primary):
    return None
"""
LIST = '["a_law"]'
FOLDER_OF = "honest-persist/conformance"
LAWS, MODULE = f"{FOLDER_OF}/replication_laws.json", f"{FOLDER_OF}/replication_fixture.py"
# label, law list, fixture. None is absent and DIRECTORY is a path that cannot be read as a file.
DIRECTORY = object()
BROKEN = (("list absent", None, FIXTURE), ("list empty", "[]", FIXTURE), ("list unreadable", DIRECTORY, FIXTURE),
          ("list not a list", "{}", FIXTURE), ("both absent", None, None), ("fixture absent", LIST, None),
          ("fixture unreadable", LIST, DIRECTORY), ("fixture incomplete", LIST, "def preflight(a, b):\n    return None\n"))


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


def probe_mutate_launcher_refuses_persist_without_usable_metadata():
    if not LAUNCHER.is_file():
        return ["python/mutate.py is absent"]
    bad = []
    others = [name for name in EVERY if name != "persist"]
    cases = [(f"{label}, {mode}", laws, fixture, selectors) for label, laws, fixture in BROKEN for mode, selectors in (("alone", ["persist"]), ("all modules", EVERY))]
    cases.append(("control with a usable list and fixture", LIST, FIXTURE, ["persist"]))
    for label, laws, fixture, selectors in cases:
        control = label.startswith("control")
        with tempfile.TemporaryDirectory() as tmp:
            case = os.path.realpath(tmp)
            files = {}
            for name in EVERY:
                files |= module(name, "caught")
                suite = f"honest-{name}/conformance/run_conformance.py"
                files[suite] = files[suite].replace('log.write("run\\n")', f'log.write("{name}\\n")')
            files |= {path: text for path, text in ((LAWS, laws), (MODULE, fixture)) if isinstance(text, str)}
            workspace(case, files)
            for path, text in ((LAWS, laws), (MODULE, fixture)):
                if text is DIRECTORY:
                    os.mkdir(f"{case}/{path}")
            os.mkdir(f"{case}/bin")
            os.mkdir(f"{case}/parent", 0o700)
            for name in ("initdb", "pg_ctl", "psql", "sync-server"):
                pathlib.Path(case, "bin", name).write_text(STAND_IN.replace("@PYTHON@", sys.executable))
                os.chmod(f"{case}/bin/{name}", 0o700)
            pathlib.Path(case, "events.jsonl").touch(mode=0o600)
            pathlib.Path(case, "plan.json").write_text(json.dumps({"events": f"{case}/events.jsonl", "rules": []}))
            done = host(["-c", WRAPPER, case, " ".join(selectors)], case, environment={"PATH": f"{case}/bin:/bin", "HONEST_SYNC_SERVER": f"{case}/bin/sync-server"})
            ran = sorted({e["name"] for e in map(json.loads, pathlib.Path(case, "events.jsonl").read_text().splitlines()) if e["event"] == "command"})
            executed = pathlib.Path(case, FOLDER_OF, "executed").exists()
            if control:
                check(bad, f"{label}: the stand-ins and the fixture do run", (ran, executed), (["initdb", "pg_ctl", "psql"], True))
                continue
            log = pathlib.Path(case, "runs.log")
            check(bad, f"{label} status", done.returncode, 1)
            check(bad, f"{label} programs run", ran, [])
            check(bad, f"{label} run parent contents", os.listdir(f"{case}/parent"), [])
            check(bad, f"{label} fixture executed", executed, False)
            check(bad, f"{label} suites run", sorted(set(log.read_text().split())) if log.exists() else [], sorted(set(selectors) - {"persist"}))
    return bad
