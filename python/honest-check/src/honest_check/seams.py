"""The cross-module seam checks (§8, §HC-REF006/§HC-REF007/§HC-REF012). The gate
loads every module's parsed declaration and reaches one door, check_seams, which
runs the three cross-module rules over the in-scope modules. The rules are pure: a
declaration arrives already parsed, so nothing here opens a file."""

import re
from pathlib import Path

from honest_design.validator import SIDE_KINDS, couples_on

from ._util import choose, pick, read_or


# The closed world-token vocabulary: a bare side-effect target naming one of these
# (or carrying a ':' env marker, or written all-uppercase) names the world, not a
# module. honest-design leaves a bare module target's `module` field empty, so a
# bare module name is told from a world token here rather than by that field alone.
_WORLD_TOKENS = {
    "DOM", "HTTP", "HTTPS", "file", "stdin", "stdout", "stderr", "clock", "random",
    "time", "network", "env", "argv", "process",
}


# inherits: hd=python/honest-check/honest-check.hd::_is_world -> feature=specs/features/honest-check.feature::_is_world identifies recognized world and resource targets -> test=python/honest-check/conformance/probe_parsed_seams_is_world.py::probe_parsed_seams_is_world
# hd: _is_world
def _is_world(target):
    return bool(target in _WORLD_TOKENS or ":" in target or target.isupper())


# inherits: hd=python/honest-check/honest-check.hd::_bare_seam -> feature=specs/features/honest-check.feature::_bare_seam keeps only a standalone bare module target -> test=python/honest-check/conformance/probe_parsed_seams_bare_seam.py::probe_parsed_seams_bare_seam
# hd: _bare_seam
def _bare_seam(caller, effect):
    target = effect["target"]
    return pick(
        _is_world(target) or re.fullmatch(_HD_IDENTIFIER, target) is None,
        lambda: [],
        lambda: [{"caller": caller, "module": target, "door": "", "direction": effect["direction"]}],
    )


# inherits: hd=python/honest-check/honest-check.hd::_seam_of -> feature=specs/features/honest-check.feature::_seam_of preserves a qualified seam and skips an empty target -> test=python/honest-check/conformance/probe_parsed_seams_seam_of.py::probe_parsed_seams_seam_of
# hd: _seam_of
def _seam_of(caller, effect):
    return pick(
        effect["target"] != "" and effect["module"] != "",
        lambda: [
            {"caller": caller, "module": effect["module"], "door": effect["door"], "direction": effect["direction"]}
        ],
        lambda: _bare_seam(caller, effect),
    )


# inherits: hd=python/honest-check/honest-check.hd::declared_seams -> feature=specs/features/honest-check.feature::declared_seams -> test=python/honest-check/conformance/probe_parsed_seams_declared_seams.py::probe_parsed_seams_declared_seams
# hd: declared_seams
def declared_seams(module):
    """Every cross-module seam one module declares — one per side effect whose target
    names another module; a world-named side effect is skipped (§8). A bare module
    target (whose declaration-parsed `module` field is empty) is kept when it names
    a module and is not a world token."""
    out = []
    for function in module["functions"]:
        caller = function["name"]
        for effect in read_or(function, "side_effects", []):
            out.extend(_seam_of(caller, effect))
    return out


def _seam_diagnostic(rule_id, path, message):
    return {
        "rule_id": rule_id,
        "severity": "error",
        "message": message,
        "source_location": path,
        "context": "",
        "fixable": rule_id in frozenset(),
    }


def _ref006_check(seam, declarations, path):
    target = declarations[seam["module"]]
    has_door = any(fn["name"] == seam["door"] for fn in target["functions"])
    return pick(
        has_door,
        lambda: [],
        lambda: [
            _seam_diagnostic(
                "HC-REF006", path,
                f"{seam['caller']} enters {seam['module']}.{seam['door']}, which module {seam['module']} declares no function of",
            )
        ],
    )


def _ref006_one(seam, declarations, path):
    skip = seam["door"] == "" or seam["module"] not in declarations
    return pick(skip, lambda: [], lambda: _ref006_check(seam, declarations, path))


def check_hc_ref006(module, declarations, path):
    """HC-REF006: a seam into a present module that declares no function of the
    named door is a dead reference (§HC-REF006)."""
    out = []
    for seam in declared_seams(module):
        out.extend(_ref006_one(seam, declarations, path))
    return out


def _ref007_check(seam, declarations, path):
    target = declarations[seam["module"]]
    function = next(filter(lambda f: f["name"] == seam["door"], target["functions"]), None)
    return pick(
        function is None or function["role"] == "boundary_in",
        lambda: [],
        lambda: [
            _seam_diagnostic(
                "HC-REF007", path,
                f"{seam['caller']} enters {seam['module']}.{seam['door']}, a {function['role']}, not a boundary_in",
            )
        ],
    )


def _ref007_one(seam, declarations, path):
    skip = seam["door"] == "" or seam["module"] not in declarations
    return pick(skip, lambda: [], lambda: _ref007_check(seam, declarations, path))


def check_hc_ref007(module, declarations, path):
    """HC-REF007: a seam onto a declared door that is not a boundary_in reaches the
    module somewhere other than its entrance (§HC-REF007)."""
    out = []
    for seam in declared_seams(module):
        out.extend(_ref007_one(seam, declarations, path))
    return out


def check_hc_ref008(module, declarations, path):
    return [
        _seam_diagnostic(
            "HC-REF008", path,
            f"{seam['caller']} names {seam['module']} without a door. Name the specific {seam['module']}.function.",
        )
        for seam in filter(
            lambda seam: not seam["door"] and seam["module"] in declarations
            and seam["module"] != module["name"],
            declared_seams(module),
        )
    ]


def _ref012_one(dependency, covered_names, workspace, path, missing_coverage_message):
    return pick(
        dependency not in workspace or dependency in covered_names,
        lambda: [],
        lambda: [
            _seam_diagnostic(
                "HC-REF012", path,
                f"the manifest depends on workspace module {dependency}, {missing_coverage_message}",
            )
        ],
    )


def check_ref012(module, manifest_deps, workspace_module_names, path):
    """Check manifest dependencies against a declaration or resolved coverage."""
    match module:
        case set() as covered_names:
            message = "which has no resolved side-effect seam or resolved pure_call"
        case declaration:
            covered_names = {seam["module"] for seam in declared_seams(declaration)}
            message = "which the declaration names no seam onto"
    out = []
    for dependency in manifest_deps:
        out.extend(_ref012_one(dependency, covered_names, workspace_module_names, path, message))
    return out


_HD_IDENTIFIER = r"[a-zA-Z_][a-zA-Z0-9_]*(?:-[a-zA-Z0-9_]+)*"
_PURE_CALL_TARGET = re.compile(rf"{_HD_IDENTIFIER}\.{_HD_IDENTIFIER}")


def _same_distribution(caller, target_module, paths, dist_roots):
    """Whether the caller and the target module are siblings in one distribution:
    both .hd paths are known in paths, they share one parent directory, AND that
    shared parent directory is a real distribution root (it holds a pyproject.toml,
    so it is a member of dist_roots). The pyproject presence was read by
    read_pyproject_dirs at the boundary and arrives in dist_roots as data; no
    filesystem read happens here (§HC-REF012, P03, P14)."""
    caller_path = read_or(paths, caller, "")
    callee_path = read_or(paths, target_module, "")
    shared_parent = pick(
        bool(caller_path) and bool(callee_path) and Path(caller_path).parent == Path(callee_path).parent,
        lambda: str(Path(caller_path).parent),
        lambda: "",
    )
    return bool(shared_parent) and shared_parent in dist_roots


def _published_strict(declaration, target_name):
    """Whether the target module publishes target_name as a pure way in across a
    distribution boundary (§HC-REF005, §HC-REF007): the function is named by the
    module's own surface: a non-internal entry target, an exports entry, or an
    __all__ entry. Publication is strict. An internal entry (its callsite begins
    "internal ") names a sibling inside the same distribution, so it does not
    publish the target to an outside cross-distribution caller and never counts
    here. A boundaryless library does not publish its whole surface, because it
    still holds interior helpers an outside module must not reach, so a function
    the surface does not name is interior and not callable."""
    entry_targets = {
        entry["target"]
        for entry in filter(
            lambda entry: not read_or(entry, "callsite", "").startswith("internal "),
            read_or(declaration or {}, "entries", []),
        )
    }
    exports = set(read_or(declaration or {}, "exports", None) or []) | set(
        read_or(declaration or {}, "__all__", None) or []
    )
    return target_name in (entry_targets | exports)


# inherits: hd=python/honest-check/honest-check.hd::pure_target_is_callable -> feature=specs/features/honest-check.feature::pure_target_is_callable -> test=python/honest-check/conformance/probe_pure_target_is_callable.py::probe_pure_target_is_callable
# inherits: hd=python/honest-check/honest-check.hd::pure_target_is_callable -> feature=specs/features/honest-check.feature::pure_target_is_callable returns true for a same-distribution sibling unpublished pure fn -> test=python/honest-check/conformance/probe_pure_target_is_callable_sibling_distribution.py::probe_pure_target_is_callable_sibling_distribution
# inherits: hd=python/honest-check/honest-check.hd::pure_target_is_callable -> feature=specs/features/honest-check.feature::pure_target_is_callable rejects a cross-distribution target published only by an internal entry -> test=python/honest-check/conformance/probe_pure_target_is_callable_internal_entry.py::probe_pure_target_is_callable_internal_entry
# hd: pure_target_is_callable
def pure_target_is_callable(target, declarations, caller="", paths=None, dist_roots=frozenset()):
    """Whether a resolved pure_call names a callable cross-module pure target
    (§HC-REF012; Adam 2026-12-03). Four conditions always hold: the target module
    is in view, it declares a function of the target name, that function is the
    plain pure `fn` role (not boundary_in/out, orchestrator or reader, never the
    retired `edge`), and it declares no side effect. Then publication splits on
    distribution: when the caller and target are same-distribution siblings (their
    .hd paths share one parent directory AND that directory is in dist_roots) the
    pure_call itself is the declared coupling, so the target is callable on the four
    conditions alone, with no entry or export. Otherwise (different parent dirs, an
    unknown path, or a shared parent dir not in dist_roots) the strict publication
    requirement is unchanged: the target must be published through a valid entry or
    export, boundaryless libraries included. It reads dist_roots as data and touches
    no world."""
    path_map = choose(paths is None, {}, paths)
    target_module, dot, target_name = target.partition(".")
    declaration = read_or(declarations, target_module, None)
    functions = pick(
        bool(dot) and declaration is not None,
        lambda: declaration["functions"],
        lambda: [],
    )
    callee = next(filter(lambda function: function["name"] == target_name, functions), None)
    always = (
        callee is not None
        and callee["role"] == "fn"
        and not read_or(callee, "side_effects", [])
    )
    published = pick(
        _same_distribution(caller, target_module, path_map, dist_roots),
        lambda: True,
        lambda: _published_strict(declaration, target_name),
    )
    return bool(always and published)


# inherits: hd=python/honest-check/honest-check.hd::resolve_pure_calls -> feature=specs/features/honest-check.feature::resolve_pure_calls returns invalid_role for impure targets -> test=python/honest-check/conformance/probe_resolve_pure_calls_impure.py::probe_resolve_pure_calls_impure
# inherits: hd=python/honest-check/honest-check.hd::resolve_pure_calls -> feature=specs/features/honest-check.feature::resolve_pure_calls returns unresolved for malformed targets -> test=python/honest-check/conformance/probe_resolve_pure_calls_malformed.py::probe_resolve_pure_calls_malformed
# inherits: hd=python/honest-check/honest-check.hd::resolve_pure_calls -> feature=specs/features/honest-check.feature::resolve_pure_calls returns unresolved for missing targets -> test=python/honest-check/conformance/probe_resolve_pure_calls_missing.py::probe_resolve_pure_calls_missing
# inherits: hd=python/honest-check/honest-check.hd::resolve_pure_calls -> feature=specs/features/honest-check.feature::resolve_pure_calls preserves resolved occurrences in declaration order -> test=python/honest-check/conformance/probe_resolve_pure_calls_ordered.py::probe_resolve_pure_calls_ordered
# hd: resolve_pure_calls
def resolve_pure_calls(module, declarations, paths=None, dist_roots=frozenset()):
    """Resolve each authored pure call without introducing an I/O seam. Passes the
    caller name, the declaration paths and dist_roots through to the predicate so it
    can decide whether the target is a same-distribution sibling, which now requires
    the shared parent directory to hold a pyproject.toml (§HC-REF012)."""
    resolutions = []
    for caller in module["functions"]:
        for target in read_or(caller, "pure_calls", []):
            target_module, _, target_name = target.partition(".")
            qualified = _PURE_CALL_TARGET.fullmatch(target) is not None
            target_module = choose(qualified, target_module, "")
            declaration = read_or(declarations, target_module, None)
            functions = pick(
                qualified and target_module != module["name"] and declaration is not None,
                lambda: declaration["functions"],
                lambda: [],
            )
            callee = next(filter(lambda function: function["name"] == target_name, functions), None)
            callable_target = callee is not None and pure_target_is_callable(
                target, declarations, module["name"], paths, dist_roots
            )
            status = choose(callee is None, "unresolved", choose(callable_target, "resolved", "invalid_role"))
            resolutions.append({
                "caller": caller["name"],
                "target": target,
                "module": target_module,
                "status": status,
            })
    return resolutions


# inherits: hd=python/honest-check/honest-check.hd::pure_call_findings -> feature=specs/features/honest-check.feature::pure_call_findings reports ordered errors at the caller declaration path -> test=python/honest-check/conformance/probe_pure_call_findings_ordered.py::probe_pure_call_findings_ordered
# hd: pure_call_findings
def pure_call_findings(calls, path):
    """Report every failed pure call in annotation order at its declaration."""
    findings = []
    for call in filter(lambda call: call["status"] != "resolved", calls):
        rule, problem = choose(
            call["status"] == "unresolved",
            ("HC-REF006", "does not resolve to a declared function in another module"),
            ("HC-REF007", "must target a plain function without side effects in a boundaryless module"),
        )
        findings.append(_seam_diagnostic(rule, path, f"{call['caller']}: pure_call {call['target']!r} {problem}"))
    return findings


# inherits: hd=python/honest-check/honest-check.hd::distribution_pure_dependencies -> feature=specs/features/honest-check.feature::distribution_pure_dependencies includes only resolved calls from the caller distribution -> test=python/honest-check/conformance/probe_distribution_pure_dependencies_resolved.py::probe_distribution_pure_dependencies_resolved
# hd: distribution_pure_dependencies
def distribution_pure_dependencies(module_name, paths, calls_by_module, dist_roots=frozenset()):
    """Collect resolved target modules from the logical modules the caller
    distribution owns. The caller distribution identity is the shared parent
    directory of the manifest-owning module's declaration AND that directory being a
    real distribution root, proven by its membership in dist_roots (it holds a
    pyproject.toml). A caller whose path is absent, or whose parent directory is not
    in dist_roots, supplies no distribution identity and contributes no evidence
    (§HC-REF012)."""
    owner_path = read_or(paths, module_name, "")
    directory = pick(bool(owner_path), lambda: str(Path(owner_path).parent), lambda: "")
    owns_distribution = bool(directory) and directory in dist_roots
    members = filter(
        lambda member: owns_distribution and member[1] and str(Path(member[1]).parent) == directory,
        paths.items(),
    )
    return {
        call["module"]
        for name, _ in members
        for call in filter(
            lambda call: call["status"] == "resolved", read_or(calls_by_module, name, [])
        )
    }


# inherits: hd=python/honest-check/honest-check.hd::distribution_seam_targets -> feature=specs/features/honest-check.feature::distribution_seam_targets includes only valid input boundaries from the caller distribution -> test=python/honest-check/conformance/probe_run_seam_rules_resolved_seam_evidence.py::probe_run_seam_rules_resolved_seam_evidence
# hd: distribution_seam_targets
def distribution_seam_targets(module_name, declarations, paths, dist_roots):
    """Collect resolved side-effect targets from the manifest owner's distribution."""
    members = filter(
        lambda member: _same_distribution(module_name, member[0], paths, dist_roots),
        declarations.items(),
    )
    seams = (
        seam
        for name, declaration in members
        for seam in filter(
            lambda seam: seam["door"] and seam["module"] != name and seam["module"] in declarations,
            declared_seams(declaration),
        )
    )
    landings = filter(
        lambda seam: any(
            function["name"] == seam["door"] and function["role"] == "boundary_in"
            for function in declarations[seam["module"]]["functions"]
        ),
        seams,
    )
    return {seam["module"] for seam in landings}


# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules checks scoped pure calls alongside I/O seams -> test=python/honest-check/conformance/probe_run_seam_rules_scoped_pure_calls.py::probe_run_seam_rules_scoped_pure_calls
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules -> test=python/honest-check/conformance/probe_run_seam_rules.py::probe_run_seam_rules
# hd: run_seam_rules
def run_seam_rules(declarations, paths, manifest_deps, dist_roots, in_scope):
    return seam_findings(declarations, paths, manifest_deps, dist_roots, in_scope)


# inherits: hd=python/honest-check/honest-check.hd::single_caller_questions -> feature=specs/features/honest-check.feature::single_caller_questions identifies a worldless module with one distinct caller -> test=python/honest-check/conformance/probe_single_caller_questions.py::probe_single_caller_questions
# hd: single_caller_questions
def single_caller_questions(declarations, paths, manifest_deps, scope):
    doors = {
        (name, function["name"])
        for name, module in declarations.items()
        for function in filter(lambda card: card["role"] == "boundary_in", module["functions"])
    }
    callers = {name: set() for name in scope}
    for caller, module in declarations.items():
        reachable = set(read_or(manifest_deps, caller, []))
        resolved = filter(lambda seam: (seam["module"], seam["door"]) in doors, declared_seams(module))
        reachable.update(seam["module"] for seam in resolved)
        for target in (reachable & callers.keys()) - {caller}:
            callers[target].add(caller)
    candidates = filter(lambda pair: len(pair[1]) == 1, callers.items())
    questions = []
    for name, sole_caller in candidates:
        effects = (
            effect
            for function in declarations[name]["functions"]
            for effect in read_or(function, "side_effects", [])
        )
        worldless = not any(
            not effect["module"] and effect["target"].partition(":")[0] in SIDE_KINDS
            for effect in effects
        )
        for caller in filter(lambda _: worldless, sole_caller):
            questions.append({
                "rule_id": "HC-REF010",
                "severity": "info",
                "message": f"Only {caller} calls worldless module {name}. Should {name} belong with {caller}?",
                "source_location": read_or(paths, name, ""),
                "context": "",
                "fixable": False,
            })
    return questions


# hd: seam_findings
def seam_findings(declarations, paths, manifest_deps, dist_roots, in_scope):
    """Resolve against the full workspace and report findings for the selected
    modules. Threads dist_roots — the distribution-root directories read at the
    boundary by read_pyproject_dirs — to resolve_pure_calls and
    distribution_pure_dependencies, so each same-distribution judgement requires
    both a shared parent directory and a pyproject.toml in it (§HC-REF012)."""
    scope = choose(len(in_scope) == 0, list(declarations.keys()), in_scope)
    workspace = list(declarations.keys())
    calls_by_module = {
        name: resolve_pure_calls(module, declarations, paths, dist_roots)
        for name, module in declarations.items()
    }
    out = []
    for name in scope:
        module = declarations[name]
        path = read_or(paths, name, "")
        dependencies = read_or(manifest_deps, name, [])
        targets = distribution_pure_dependencies(name, paths, calls_by_module, dist_roots)
        targets.update(distribution_seam_targets(name, declarations, paths, dist_roots))
        covered_names = set(
            filter(
                lambda dependency: dependency in targets
                or any(_same_distribution(dependency, target, paths, dist_roots) for target in targets),
                dependencies,
            )
        )
        out.extend(check_hc_ref006(module, declarations, path))
        out.extend(check_hc_ref007(module, declarations, path))
        out.extend(pure_call_findings(calls_by_module[name], path))
        out.extend(check_ref012(covered_names, dependencies, workspace, path))
    out.extend(single_caller_questions(declarations, paths, manifest_deps, scope))
    return out + named_resource_questions(declarations, paths, scope)


# hd: check_seams
def check_seams(declarations, paths, manifest_deps, dist_roots, in_scope):
    """The door the honest-pre-commit gate reaches (§8): hand the five inputs to
    run_seam_rules and return the combined diagnostics, holding no logic itself.
    dist_roots is the set of distribution-root directories the gate's declared
    reader read_pyproject_dirs read at the boundary and handed in as data, threaded
    unchanged so a sibling pure_call needs no entry or export only when the shared
    parent directory is a real distribution root (§HC-REF012)."""
    return _gate_seams(declarations, paths, manifest_deps, dist_roots, in_scope)


# hd: _gate_seams
def _gate_seams(declarations, paths, manifest_deps, dist_roots, in_scope):
    bare_findings = _bare_findings(declarations, paths, in_scope)
    return run_seam_rules(declarations, paths, manifest_deps, dist_roots, in_scope) + bare_findings


# hd: _bare_findings
def _bare_findings(declarations, paths, in_scope):
    scope = choose(len(in_scope) == 0, list(declarations), in_scope)
    return [
        finding
        for name in scope
        for finding in check_hc_ref008(declarations[name], declarations, read_or(paths, name, ""))
    ]


# inherits: hd=python/honest-check/honest-check.hd::named_resource_questions -> feature=specs/features/honest-check.feature::named_resource_questions excludes explicitly connected modules -> test=python/honest-check/conformance/probe_check_seams_named_resource.py::probe_named_resource_questions_exclude_seams
# hd: named_resource_questions
def named_resource_questions(declarations, paths, scope):
    readers = {}
    writers = {}
    named_seams = set()
    for name, declaration in declarations.items():
        named_seams.update(frozenset((name, seam["module"])) for seam in declared_seams(declaration))
        effects = (
            effect
            for function in declaration["functions"]
            for effect in read_or(function, "side_effects", [])
        )
        world_effects = filter(
            lambda effect: not effect["module"]
            and effect["target"].partition(":")[0] in SIDE_KINDS
            and couples_on(effect["target"]),
            effects,
        )
        for effect in world_effects:
            resource = effect["target"]
            direction = effect["direction"]
            for index in choose(direction in ("reads", "reads_writes"), (readers,), ()):
                index.setdefault(resource, set()).add(name)
            for index in choose(direction in ("writes", "reads_writes"), (writers,), ()):
                index.setdefault(resource, set()).add(name)
    pairs = (
        (resource, writer, reader)
        for resource in sorted(writers.keys() & readers.keys())
        for writer in sorted(writers[resource].intersection(scope))
        for reader in sorted(readers[resource])
    )
    unnamed_pairs = filter(
        lambda pair: pair[1] != pair[2] and frozenset((pair[1], pair[2])) not in named_seams,
        pairs,
    )
    return [
        {
            "rule_id": "HC-REF009",
            "severity": "info",
            "message": f"{writer} writes {resource} and {reader} reads it. Is this coupling intended?",
            "source_location": read_or(paths, writer, ""),
            "context": "",
            "fixable": False,
        }
        for resource, writer, reader in unnamed_pairs
    ]
