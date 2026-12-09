"""The temporary workspace of the probes that run the harness in a second interpreter from a copy of its source."""

import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile

from _support import SRC

HERE = pathlib.Path(__file__).resolve().parent
OLDER = ("mutate", "mutate_capture", "mutate_report", "mutate_report_run")

# Runs in the second interpreter. It writes which files would be imported, runs the program, then writes which were.
BOOTSTRAP = r'''
import hashlib as _hashlib, importlib.machinery as _machinery, json as _json, sys as _sys
_proofs, _program = _sys.argv.pop(1), _sys.argv.pop(1)
_older = ("mutate", "mutate_capture", "mutate_report", "mutate_report_run")

def _entry(path):
    with open(path, "rb") as handle:
        return [path, _hashlib.sha256(handle.read()).hexdigest()]

def _write(name, found):
    with open(_proofs + "/" + name, "w") as handle:
        _json.dump(found, handle)

_package = _machinery.PathFinder.find_spec("honest_mutation")
_would = {}
if _package is not None and _package.origin is not None:
    _would["honest_mutation"] = _entry(_package.origin)
    for _name in ("run", "capture", "report"):
        _found = _machinery.PathFinder.find_spec("honest_mutation." + _name, _package.submodule_search_locations)
        if _found is not None:
            _would["honest_mutation." + _name] = _entry(_found.origin)
_write("before.json", _would)
try:
    exec(compile(_program, "<probe program>", "exec"), _sys.modules["__main__"].__dict__)
finally:
    _did = {}
    for _name, _module in list(_sys.modules.items()):
        if _name == "honest_mutation" or _name.startswith("honest_mutation.") or _name in _older:
            _file = getattr(_module, "__file__", None)
            if _file is not None:
                _did[_name] = _entry(_file)
    _write("after.json", _did)
'''


# hd: build_tree
def build_tree(root, files):
    return make_workspace(root, files)


# hd: make_workspace
def make_workspace(root, files):
    sources = read_sources_of_package()
    write_workspace(root, sources, pin_of(sources), files)


# hd: read_sources_of_package
def read_sources_of_package():
    return {path.name: path.read_text(encoding="utf-8") for path in sorted((SRC / "honest_mutation").glob("*.py"))}


# hd: pin_of
def pin_of(sources):
    return {name: hashlib.sha256(text.encode("utf-8")).hexdigest() for name, text in sources.items()}


# hd: write_workspace
def write_workspace(root, sources, pin, files):
    found = os.stat(root)
    temporary = os.path.realpath(tempfile.gettempdir()) + os.sep
    match (found.st_uid == os.geteuid(), os.path.realpath(root).startswith(temporary)):
        case (True, True):
            pass
        case _:
            raise ValueError(f"workspace.refused: {root} is not the user's own directory inside {temporary}")
    harness = pathlib.Path(root, ".harness")
    try:
        harness.mkdir()
    except FileExistsError:
        raise ValueError(f"workspace.refused: {root} already holds a workspace") from None
    copy = harness / "src" / "honest_mutation"
    copy.mkdir(parents=True)
    (harness / "tmp").mkdir()
    for name, text in sources.items():
        (copy / name).write_bytes(text.encode("utf-8"))
    (harness / "pin.json").write_text(json.dumps(pin), encoding="utf-8")
    for path, text in files.items():
        target = pathlib.Path(root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


# hd: child_search_path
def child_search_path(copy, search, excluded):
    return [copy, *filter(lambda entry: entry and entry not in excluded, search)]


# hd: proof_faults
def proof_faults(loaded, copy, pin):
    def fault(item):
        name, (path, digest) = item
        match (name in OLDER, os.path.dirname(path) == copy, pin.get(os.path.basename(path)) == digest):
            case (True, _, _):
                return f"a module of the older layout was loaded: {name}"
            case (False, False, _):
                return f"{name} came from outside the copy: {path}"
            case (False, True, False):
                return f"{name} differs from the pinned source"
        return None

    absent = {True: [], False: ["the package was not imported"]}["honest_mutation" in loaded]
    return [*absent, *filter(None, map(fault, sorted(loaded.items())))]


# hd: launch
def launch(root, script, payload, cwd, environment, timeout):
    harness = pathlib.Path(root, ".harness")
    for left in (harness / "before.json", harness / "after.json", pathlib.Path(root, "result.json")):
        left.unlink(missing_ok=True)
    def competes(entry):
        return any((pathlib.Path(entry).resolve() == HERE, os.path.isdir(os.path.join(entry, "honest_mutation"))))

    excluded = list(filter(competes, filter(None, sys.path)))
    paths = child_search_path(str(harness / "src"), sys.path, excluded)
    env = {**os.environ, "TMPDIR": str(harness / "tmp"), **environment, "PYTHONPATH": os.pathsep.join(paths), "PYTHONDONTWRITEBYTECODE": "1"}
    env = dict(filter(lambda item: item[1] is not None, env.items()))
    command = [sys.executable, "-c", BOOTSTRAP, str(harness), script, json.dumps(payload), str(pathlib.Path(root, "result.json"))]
    try:
        done = subprocess.run(command, cwd=cwd, env=env, text=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"exit": None, "stdout": "", "stderr": ""}
    return {"exit": done.returncode, "stdout": done.stdout, "stderr": done.stderr}


# hd: read_outcome
def read_outcome(root):
    def text(path):
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None

    harness = pathlib.Path(root, ".harness")
    before, after = (text(harness / name) for name in ("before.json", "after.json"))
    return {"before": json.loads(before or "null"), "after": json.loads(after or "null"), "result": text(pathlib.Path(root, "result.json"))}


# hd: child
def child(root, script, payload, cwd, environment, timeout):
    return run_in_workspace(root, script, payload, cwd, environment, timeout)


# hd: run_in_workspace
def run_in_workspace(root, script, payload, cwd, environment, timeout):
    match "PYTHONPATH" in environment:
        case True:
            return None, "refused: a caller may not set PYTHONPATH"
    done = launch(root, script, payload, cwd, environment, timeout)
    match done["exit"]:
        case None:
            return None, "timed out"
    seen = read_outcome(root)
    pin = json.loads(pathlib.Path(root, ".harness", "pin.json").read_text(encoding="utf-8"))
    copy = os.path.join(os.path.realpath(root), ".harness", "src", "honest_mutation")
    proofs = (seen["before"], seen["after"])
    faults = [fault for loaded in filter(lambda proof: proof is not None, proofs) for fault in proof_faults(loaded, copy, pin)]
    match (faults, seen["result"], None in proofs):
        case ([_, *_], _, _):
            return None, f"refused: {faults}"
        case (_, None, _):
            return None, f"exit {done['exit']}: {done['stderr'][-400:]}"
        case (_, _, True):
            return None, f"refused: no proof of what was imported, exit {done['exit']}: {done['stderr'][-200:]}"
    return json.loads(seen["result"]), subprocess.CompletedProcess([], done["exit"], done["stdout"], done["stderr"])
