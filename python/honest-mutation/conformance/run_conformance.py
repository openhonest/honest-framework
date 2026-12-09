"""The default conformance command of honest-mutation: the listed synthetic probes against ../src, and no other."""
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
LIMIT_SECONDS = 900


# hd: main
def main(argv):
    match argv:
        case []:
            return run_inventory(argv)
    return 2


# inherits: hd=python/honest-mutation/honest-mutation-conformance.hd::run_inventory -> feature=specs/features/honest-mutation-conformance.feature::run_inventory never reaches a live probe -> test=python/honest-mutation/conformance/probe_run_conformance_never_reaches_a_live_probe.py::probe_run_conformance_never_reaches_a_live_probe
# inherits: hd=python/honest-mutation/honest-mutation-conformance.hd::run_inventory -> feature=specs/features/honest-mutation-conformance.feature::run_inventory runs no probe when the inventory is faulty -> test=python/honest-mutation/conformance/probe_run_conformance_inventory_is_closed.py::probe_run_conformance_inventory_is_closed
# hd: run_inventory
def run_inventory(argv):
    inventory = read_inventory()
    faults = inventory_faults(inventory)
    match faults:
        case []:
            results = list(map(run_probe, inventory["listed"]))
        case _:
            results = []
    print_result(faults, results)
    return judge(faults, results)


# inherits: hd=python/honest-mutation/honest-mutation-conformance.hd::read_inventory -> feature=specs/features/honest-mutation-conformance.feature::read_inventory of the checked-in folder lists no live probe -> test=python/honest-mutation/conformance/probe_checked_in_inventory_excludes_the_six.py::probe_checked_in_inventory_excludes_the_six
# hd: read_inventory
def read_inventory():
    try:
        listed = (HERE / "synthetic.txt").read_text(encoding="utf-8").split()
    except FileNotFoundError:
        listed = []
    return {"listed": listed, "present": sorted(path.stem for path in HERE.glob("probe_*.py"))}


# hd: inventory_faults
def inventory_faults(inventory):
    listed, present = inventory["listed"], inventory["present"]
    faults = [f"not listed: {name}" for name in sorted(set(present) - set(listed))]
    faults += [f"no file: {name}" for name in sorted(set(listed) - set(present))]
    faults += [f"listed twice: {name}" for name in sorted(set(filter(lambda name: listed.count(name) > 1, listed)))]
    match listed:
        case []:
            return [*faults, "the list is empty"]
    return faults


# inherits: hd=python/honest-mutation/honest-mutation-conformance.hd::run_probe -> feature=specs/features/honest-mutation-conformance.feature::run_probe refuses a PostgreSQL program launched through subprocess -> test=python/honest-mutation/conformance/probe_run_conformance_refuses_programs_that_are_not_stand_ins.py::probe_run_conformance_refuses_programs_that_are_not_stand_ins
# inherits: hd=python/honest-mutation/honest-mutation-conformance.hd::run_probe -> feature=specs/features/honest-mutation-conformance.feature::run_probe proves which package ran -> test=python/honest-mutation/conformance/probe_run_conformance_requires_the_package_under_test.py::probe_run_conformance_requires_the_package_under_test
# hd: run_probe
def run_probe(name):
    source = HERE.parent / "src"
    with tempfile.TemporaryDirectory() as scratch, tempfile.TemporaryDirectory() as logs:
        temporary, log = os.path.realpath(scratch), os.path.join(logs, "log")
        paths = [str(HERE / "_hook"), str(source), str(HERE), *filter(lambda entry: pathlib.Path(entry).resolve() != HERE, filter(None, sys.path))]
        environment = {**os.environ, "TMPDIR": temporary, "CONFORMANCE_TMP": temporary, "CONFORMANCE_LOG": log, "CONFORMANCE_SRC": str(source / "honest_mutation"),
                       "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": os.pathsep.join(paths)}
        program = f"import {name} as module\nfound = module.{name}()\nprint(found)\nraise SystemExit(0 if found == [] else 1)"
        try:
            done = subprocess.run([sys.executable, "-c", program], env=environment, cwd=HERE, capture_output=True, text=True, timeout=LIMIT_SECONDS)
            ending, detail = {True: "passed", False: "failed"}[done.returncode == 0], (done.stdout + done.stderr)[-2000:]
        except subprocess.TimeoutExpired:
            ending, detail = "timed_out", f"no answer in {LIMIT_SECONDS} seconds"
        try:
            recorded = pathlib.Path(log).read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            recorded = []
    for word in ("refused", "foreign_import"):
        match list(filter(lambda line: line.startswith(word + " "), recorded)):
            case [first, *_]:
                return {"name": name, "ending": word, "detail": first}
    return {"name": name, "ending": ending, "detail": detail}


# hd: judge
def judge(faults, results):
    match (faults, results):
        case ([], [_, *_]):
            return int(any(map(lambda result: result["ending"] != "passed", results)))
    return 1


# hd: print_result
def print_result(faults, results):
    for fault in faults:
        print(fault)
    for result in filter(lambda result: result["ending"] != "passed", results):
        print(f"{result['name']} {result['ending']}")
    print(f"{list(map(lambda result: result['ending'], results)).count('passed')} of {len(results)} probes passed")


match __name__:
    case "__main__":
        sys.exit(main(sys.argv[1:]))
