"""The cross-module seam checks (§8, §HC-REF006/§HC-REF007/§HC-REF012). The gate
loads every module's parsed declaration and reaches one door, check_seams, which
runs the three cross-module rules over the in-scope modules. The rules are pure: a
declaration arrives already parsed, so nothing here opens a file."""

import re
from pathlib import Path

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


# inherits: hd=python/honest-check/honest-check.hd::_seam_diagnostic -> feature=specs/features/honest-check.feature::_seam_diagnostic preserves the supplied rule path and message -> test=python/honest-check/conformance/probe_seam_diagnostic.py::probe_seam_diagnostic
# hd: _seam_diagnostic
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


# inherits: hd=python/honest-check/honest-check.hd::_ref012_one -> feature=specs/features/honest-check.feature::_ref012_one returns no diagnostic for an external dependency -> test=python/honest-check/conformance/probe_ref012_external.py::probe_ref012_external
# inherits: hd=python/honest-check/honest-check.hd::_ref012_one -> feature=specs/features/honest-check.feature::_ref012_one returns no diagnostic for a covered workspace dependency -> test=python/honest-check/conformance/probe_ref012_covered.py::probe_ref012_covered
# inherits: hd=python/honest-check/honest-check.hd::_ref012_one -> feature=specs/features/honest-check.feature::_ref012_one emits one error with the supplied path and wording -> test=python/honest-check/conformance/probe_ref012_uncovered.py::probe_ref012_uncovered
# hd: _ref012_one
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


# inherits: hd=python/honest-check/honest-check.hd::check_ref012 -> feature=specs/features/honest-check.feature::check_ref012 requires explicit empty evidence despite a legacy local seam -> test=python/honest-check/conformance/probe_resolved_ref012_empty.py::probe_resolved_ref012_empty
# inherits: hd=python/honest-check/honest-check.hd::check_ref012 -> feature=specs/features/honest-check.feature::check_ref012 uses only supplied resolved names in manifest order -> test=python/honest-check/conformance/probe_resolved_ref012_order.py::probe_resolved_ref012_order
# inherits: hd=python/honest-check/honest-check.hd::check_ref012 -> feature=specs/features/honest-check.feature::check_ref012 -> test=python/honest-check/conformance/probe_check_ref012.py::probe_check_ref012
# hd: check_ref012
def check_ref012(module, manifest_deps, workspace_module_names, path):
    """Check each manifest dependency using legacy declarations or explicit resolved evidence."""
    match module:
        case set():
            covered_names = module
            missing_coverage_message = "which has no resolved side-effect seam or resolved pure_call"
        case _:
            covered_names = {seam["module"] for seam in declared_seams(module)}
            missing_coverage_message = "which the declaration names no seam onto"

    out = []
    for dependency in manifest_deps:
        out.extend(
            _ref012_one(dependency, covered_names, workspace_module_names, path, missing_coverage_message)
        )
    return out


_HD_IDENTIFIER = r"[a-zA-Z_][a-zA-Z0-9_]*(?:-[a-zA-Z0-9_]+)*"
_PURE_CALL_TARGET = re.compile(rf"{_HD_IDENTIFIER}\.{_HD_IDENTIFIER}")


# inherits: hd=python/honest-check/honest-check.hd::pure_target_is_callable -> feature=specs/features/honest-check.feature::pure_target_is_callable -> test=python/honest-check/conformance/probe_pure_target_is_callable.py::probe_pure_target_is_callable
# hd: pure_target_is_callable
def pure_target_is_callable(target, declarations):
    """Whether a resolved pure_call names a function another module publishes as a
    pure way in (§HC-REF012): the module half is in view, declares a function of
    the target name whose role is the plain `fn`, that function declares no side
    effect, and the module publishes it through a valid entry or export."""
    target_module, dot, target_name = target.partition(".")
    declaration = read_or(declarations, target_module, None)
    functions = pick(
        bool(dot) and declaration is not None,
        lambda: declaration["functions"],
        lambda: [],
    )
    callee = next(filter(lambda function: function["name"] == target_name, functions), None)
    entry_targets = set(
        entry["target"] for entry in read_or(declaration or {}, "entries", [])
    )
    exports = set(read_or(declaration or {}, "exports", None) or []) | set(
        read_or(declaration or {}, "__all__", None) or []
    )
    # Published as a pure way in means named by the target module's own surface:
    # an entry or export target, which is an entry target, an exports entry, or an
    # __all__ entry (§HC-REF005, §HC-REF007). Publication is strict. A boundaryless
    # library does not publish its whole surface, because it still holds interior
    # helpers an outside module must not reach, so a function the surface does not
    # name is interior and not callable.
    surface = entry_targets | exports
    published = target_name in surface
    return bool(
        callee is not None
        and callee["role"] == "fn"
        and not read_or(callee, "side_effects", [])
        and published
    )


# inherits: hd=python/honest-check/honest-check.hd::resolve_pure_calls -> feature=specs/features/honest-check.feature::resolve_pure_calls returns invalid_role for impure targets -> test=python/honest-check/conformance/probe_resolve_pure_calls_impure.py::probe_resolve_pure_calls_impure
# inherits: hd=python/honest-check/honest-check.hd::resolve_pure_calls -> feature=specs/features/honest-check.feature::resolve_pure_calls returns unresolved for malformed targets -> test=python/honest-check/conformance/probe_resolve_pure_calls_malformed.py::probe_resolve_pure_calls_malformed
# inherits: hd=python/honest-check/honest-check.hd::resolve_pure_calls -> feature=specs/features/honest-check.feature::resolve_pure_calls returns unresolved for missing targets -> test=python/honest-check/conformance/probe_resolve_pure_calls_missing.py::probe_resolve_pure_calls_missing
# inherits: hd=python/honest-check/honest-check.hd::resolve_pure_calls -> feature=specs/features/honest-check.feature::resolve_pure_calls preserves resolved occurrences in declaration order -> test=python/honest-check/conformance/probe_resolve_pure_calls_ordered.py::probe_resolve_pure_calls_ordered
# hd: resolve_pure_calls
def resolve_pure_calls(module, declarations):
    """Resolve each authored pure call without introducing an I/O seam."""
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
            callable_target = callee is not None and pure_target_is_callable(target, declarations)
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


# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies includes only resolved calls from the caller distribution -> test=python/honest-check/conformance/probe_distribution_pure_dependencies_resolved.py::probe_distribution_pure_dependencies_resolved
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies credits a caller in the exact registered parent folder -> test=python/honest-check/conformance/probe_dependency_caller_folder.py::probe_dependency_caller_folder
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies credits target names in the exact registered parent folder -> test=python/honest-check/conformance/probe_dependency_target_folder.py::probe_dependency_target_folder
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies excludes callers with unknown registered paths -> test=python/honest-check/conformance/probe_dependency_caller_no_path.py::probe_dependency_caller_no_path
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies excludes targets with unknown registered paths -> test=python/honest-check/conformance/probe_dependency_target_no_path.py::probe_dependency_target_no_path
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies excludes unloaded names from folder membership -> test=python/honest-check/conformance/probe_dependency_unloaded_names.py::probe_dependency_unloaded_names
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies resolves the exact authored seam target before crediting siblings -> test=python/honest-check/conformance/probe_dependency_exact_target.py::probe_dependency_exact_target
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies excludes resolved couplings within the caller folder -> test=python/honest-check/conformance/probe_dependency_own_folder.py::probe_dependency_own_folder
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies credits a target sibling through a published pure call -> test=python/honest-check/conformance/probe_dependency_pure_sibling.py::probe_dependency_pure_sibling
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies deduplicates repeated seams and pure calls -> test=python/honest-check/conformance/probe_dependency_deduplication.py::probe_dependency_deduplication
# hd: distribution_dependencies
def distribution_dependencies(module_name, declarations, paths, calls_by_module):
    """Credit loaded distribution siblings after resolving the exact authored target."""
    registered = filter(lambda item: item[1] and item[0] in declarations, paths.items())
    directories = {name: Path(path).parent for name, path in registered}
    owner_directory = read_or(directories, module_name, None)
    callers = [
        name for name, _ in filter(lambda item: item[1] == owner_directory, directories.items())
    ]
    seams = (
        seam for caller in callers for seam in declared_seams(declarations[caller])
    )
    valid_seams = filter(
        lambda seam: seam["door"] and seam["module"] in declarations and any(
            function["name"] == seam["door"] and function["role"] == "boundary_in"
            for function in declarations[seam["module"]]["functions"]
        ),
        seams,
    )
    seam_targets = {seam["module"] for seam in valid_seams}
    pure_targets = {
        call["module"]
        for caller in callers
        for call in filter(
            lambda call: call["status"] == "resolved", read_or(calls_by_module, caller, [])
        )
    }
    registered_targets = (seam_targets | pure_targets) & directories.keys()
    target_directories = {directories[target] for target in registered_targets} - {owner_directory}
    return {
        name for name, _ in filter(lambda item: item[1] in target_directories, directories.items())
    }


# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules checks scoped pure calls alongside I/O seams -> test=python/honest-check/conformance/probe_run_seam_rules_scoped_pure_calls.py::probe_run_seam_rules_scoped_pure_calls
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules uses an out-of-scope caller sibling and target sibling for coverage -> test=python/honest-check/conformance/probe_seam_rules_sibling_coverage.py::probe_seam_rules_sibling_coverage
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules reports missing coverage at the owner and invalid landings at their callers -> test=python/honest-check/conformance/probe_seam_rules_invalid_locations.py::probe_seam_rules_invalid_locations
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules passes empty evidence for invalid seams on the manifest owner -> test=python/honest-check/conformance/probe_seam_rules_empty_owner.py::probe_seam_rules_empty_owner
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules accepts a resolved pure call as dependency evidence -> test=python/honest-check/conformance/probe_check_ref012_pure_call_satisfies.py::probe_check_ref012_pure_call_satisfies
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules errors on a dependency with neither a seam nor a pure call -> test=python/honest-check/conformance/probe_check_ref012_neither.py::probe_check_ref012_neither
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules errors on a dependency whose only pure call is non-callable -> test=python/honest-check/conformance/probe_check_ref012_noncallable.py::probe_check_ref012_noncallable
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules needs no honest-parse deferral once honest-parse publishes its pure functions -> test=python/honest-check/conformance/probe_check_ref012_parse_deferral.py::probe_check_ref012_parse_deferral
# hd: run_seam_rules
def run_seam_rules(declarations, paths, manifest_deps, in_scope):
    """Resolve against the full workspace and report findings for the selected modules."""
    scope = choose(len(in_scope) == 0, list(declarations.keys()), in_scope)
    workspace = list(declarations.keys())
    calls_by_module = {
        name: resolve_pure_calls(module, declarations) for name, module in declarations.items()
    }
    out = []
    for name in scope:
        module = declarations[name]
        path = read_or(paths, name, "")
        dependencies = read_or(manifest_deps, name, [])
        covered_names = distribution_dependencies(name, declarations, paths, calls_by_module)
        out.extend(check_hc_ref006(module, declarations, path))
        out.extend(check_hc_ref007(module, declarations, path))
        out.extend(pure_call_findings(calls_by_module[name], path))
        out.extend(check_ref012(covered_names, dependencies, workspace, path))
    return out


def check_seams(declarations, paths, manifest_deps, in_scope):
    """The door the honest-pre-commit gate reaches (§8): hand the inputs to
    run_seam_rules and return the combined diagnostics, holding no logic itself."""
    return run_seam_rules(declarations, paths, manifest_deps, in_scope)
