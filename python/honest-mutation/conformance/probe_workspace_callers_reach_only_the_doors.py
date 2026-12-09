# scenario: build_tree is reached by its callers as a declared door
# inherits: hd=python/honest-mutation/honest-mutation-workspace.hd::build_tree -> feature=specs/features/honest-mutation-workspace.feature::build_tree is reached by its callers as a declared door -> test=python/honest-mutation/conformance/probe_workspace_callers_reach_only_the_doors.py::probe_workspace_callers_reach_only_the_doors
# scenario: child is reached by its callers as a declared door
# inherits: hd=python/honest-mutation/honest-mutation-workspace.hd::child -> feature=specs/features/honest-mutation-workspace.feature::child is reached by its callers as a declared door -> test=python/honest-mutation/conformance/probe_workspace_callers_reach_only_the_doors.py::probe_workspace_callers_reach_only_the_doors
"""Every name a probe imports from _workspace is a boundary_in door of its declaration, each door hands the call to one orchestrator no probe imports, and each door carries one import:_workspace entry."""

import ast
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
DECLARATION = HERE.parent / "honest-mutation-workspace.hd"
HELPER = HERE / "_workspace.py"


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_workspace_callers_reach_only_the_doors():
    bad = []
    text = DECLARATION.read_text(encoding="utf-8")
    doors = dict(re.findall(r"^\s*boundary_in fn (\w+)\s*:.*?\binvokes (\w+)", text, re.M))
    orchestrators = re.findall(r"^\s*orchestrator fn (\w+)\s*:", text, re.M)
    imported, callers = {}, 0
    for path in sorted(HERE.glob("*.py")):
        if path.name == "_workspace.py":
            continue
        names = {alias.name for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(node, ast.ImportFrom) and node.module == "_workspace" for alias in node.names}
        callers += bool(names)
        for name in names:
            imported.setdefault(name, []).append(path.name)
    check(bad, "the helper has callers", callers > 0, True)
    check(bad, "the declaration has boundary_in doors", sorted(doors) != [], True)
    check(bad, "every name a caller imports is a declared door", sorted(set(imported) - set(doors)), [])
    check(bad, "every declared door is imported by a caller", sorted(set(doors) - set(imported)), [])
    check(bad, "no caller imports an orchestrator", sorted(set(imported) & set(orchestrators)), [])
    check(bad, "each door hands over to a different declared orchestrator", sorted(doors.values()), sorted(set(doors.values()) & set(orchestrators)))
    check(bad, "no orchestrator is left without a door", sorted(set(orchestrators) - set(doors.values())), [])
    check(bad, "each door has one import:_workspace entry and no orchestrator has one", sorted(re.findall(r'^\s*entry "import:_workspace" -> (\w+)\s*$', text, re.M)), sorted(doors))
    check(bad, "no other entry names the helper", [e for e in re.findall(r'^\s*entry "([^"]*)"', text, re.M) if e != "import:_workspace"], [])
    functions = {node.name: node for node in ast.parse(HELPER.read_text(encoding="utf-8")).body if isinstance(node, ast.FunctionDef)}
    for door, orchestrator in sorted(doors.items()):
        node = functions.get(door)
        if node is None:
            bad.append(f"{door}: declared as a door and not defined")
            continue
        names = [argument.arg for argument in node.args.args]
        only = node.body[0] if len(node.body) == 1 else None
        handed = (isinstance(only, ast.Return) and isinstance(only.value, ast.Call) and isinstance(only.value.func, ast.Name) and only.value.func.id == orchestrator
                  and [getattr(argument, "id", None) for argument in only.value.args] == names and not only.value.keywords)
        check(bad, f"{door} is one return of {orchestrator} called with its own parameters in order", handed, True)
    return bad
