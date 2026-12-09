# scenario: schedule_report names why persist was refused and keeps its exit status
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report names why persist was refused and keeps its exit status -> test=python/honest-mutation/conformance/probe_mutate_launcher_names_why_persist_was_refused.py::probe_mutate_launcher_names_why_persist_was_refused
"""schedule_report names why persist was refused and keeps its exit status."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile

from _launcher import LAUNCHER, host, module, search_path, workspace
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


def probe_mutate_launcher_names_why_persist_was_refused():
    if not LAUNCHER.is_file():
        return ["python/mutate.py is absent"]
    bad = []
    unverified = FIXTURE.replace("    return None\ndef open_primary", "    return {'code': 'listener_unverified', 'advice': 'listener startup is unavailable'}\ndef open_primary")
    cases = (("list absent", None, FIXTURE, "replication_laws_missing"), ("list empty", "[]", FIXTURE, "replication_laws_missing"),
             ("list unusable", "{}", FIXTURE, "replication_laws_unusable"), ("fixture absent", LIST, None, "fixture_unloadable"),
             ("capability unverified", LIST, unverified, "listener_unverified"))
    for label, laws, fixture, code in cases:
        with tempfile.TemporaryDirectory() as tmp:
            case = os.path.realpath(tmp)
            files = module("persist", "caught")
            files |= {path: text for path, text in ((LAWS, laws), (MODULE, fixture)) if text is not None}
            workspace(case, files)
            os.mkdir(f"{case}/bin")
            os.mkdir(f"{case}/parent", 0o700)
            done = host(["-c", WRAPPER, case, f"--evidence-report={case}/report.json persist"], case, environment={"PATH": f"{case}/bin:/bin"})
            named = [line for line in done.stderr.splitlines() if "refused before any database work" in line]
            check(bad, f"{label} status", done.returncode, 1)
            check(bad, f"{label} refusal lines", len(named), 1)
            check(bad, f"{label} code named", code in "".join(named), True)
            check(bad, f"{label} not described as a worker or the clock", [w for w in ("worker or its channel", "judged by the clock") if w in done.stderr], [])
            report = pathlib.Path(case, "report.json")
            check(bad, f"{label} report observation", [json.loads(report.read_text())[k] for k in ("complete", "baseline")] if report.exists() else "no report", [False, "undecided"])
    # A stderr that rejects the write changes no exit status, up to the end of the process.
    with tempfile.TemporaryDirectory() as tmp:
        case = os.path.realpath(tmp)
        workspace(case, module("persist", "caught"))
        os.mkdir(f"{case}/bin")
        os.mkdir(f"{case}/parent", 0o700)
        read_end, write_end = os.pipe()
        os.close(read_end)
        environment = {**os.environ, "PATH": f"{case}/bin:/bin", "PYTHONPATH": search_path([]), "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            done = subprocess.run([sys.executable, "-c", WRAPPER, case, "persist"], cwd=case, env=environment, stdout=subprocess.DEVNULL, stderr=write_end, timeout=150)
        finally:
            os.close(write_end)
        check(bad, "broken stderr status", done.returncode, 1)
    return bad
