"""The opt-in mutation gate report and the comparison of two reports (honest-test section 9.7)."""

import hashlib
import importlib.machinery
import io
import json
import os
import sys
import tempfile

from honest_parse import parse, walk

_INT, _STR, _BOOL = "int", "str", "bool"
_OBSERVATIONS = ("word", ("caught", "survived", "undecided", "unspliced", "not_run"))
_CAUSES = ("word", ("time_bound", "memory_bound", "storage_bound", "harness_fault", "stale_source", "unknown_site", "invalid_span", "original_mismatch", "no_change"))
_SPAN = {"start_byte": _INT, "end_byte": _INT}
_APPROVAL = {"reason_sha256": _STR}
# The six values that make one located identity (section 9.7.6).
_LOCATED_IDENTITY = ("unit", "unit_sha256", "change_kind", "span", "original_sha256", "replacement_sha256")
_ENTRY = {
    "identity": {"unit": _STR, "unit_sha256": ("maybe", _STR), "change_kind": _STR, "span": ("maybe", _SPAN), "generator_evidence_sha256": ("maybe", _STR), "original_sha256": ("maybe", _STR), "replacement_sha256": ("maybe", _STR)},
    "anchor": ("maybe", {"definition_sha256": _STR, "span": _SPAN}),
    "observation": _OBSERVATIONS,
    "cause": ("maybe", _CAUSES),
    "approval": ("maybe", _APPROVAL),
    "shared_run": ("maybe", _INT),
    "law": ("maybe", _STR),
}
# Format 1.0 has no law, so an absent key decodes as NOTHING.
_MAY_BE_ABSENT = frozenset({"law"})
# The shape of an encoded report, read by decode_report.
_DOCUMENT = {
    "format": {"major": _INT, "minor": _INT},
    "complete": _BOOL,
    "incomplete_cause": ("maybe", ("word", ("baseline_failed", "baseline_undecided", "inventory_unavailable", "numeric_decode_refused", "numeric_render_refused", "interrupted", "inputs_changed", "harness_fault", "artifact_identity_unverified"))),
    "baseline": ("maybe", ("word", ("passed", "failed", "undecided"))),
    "module": _STR,
    "only": ("maybe", _STR),
    "files": ("list", {"path": _STR, "kind": ("word", ("mutated_source", "loaded_source", "suite", "set_aside", "configuration", "parser_artifact")), "sha256": ("maybe", _STR)}),
    "units": ("list", {"path": _STR, "sha256": _STR, "in_scope": _BOOL, "definitions": ("maybe", ("list", {"sha256": _STR, "span": _SPAN}))}),
    "generator_sha256": _STR,
    "runtime": {"implementation": _STR, "version": _STR},
    "dependency_sha256": _STR,
    "bounds": {"timeout_seconds": _INT, "deadline_seconds": _INT, "memory_bytes": _INT},
    "unverified_artifacts": ("list", _STR),
    "units_without_inventory": ("list", {"path": _STR, "sha256": ("maybe", _STR)}),
    "entries": ("list", _ENTRY),
    "unmatched_approvals": ("list", _APPROVAL),
    "gate_verdict": ("maybe", ("word", ("passed", "failed"))),
}


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::open_report -> feature=specs/features/honest-mutation.feature::open_report returns the request fault of an invalid request and touches nothing -> test=python/honest-mutation/conformance/probe_open_report_invalid.py::probe_open_report_invalid
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::open_report -> feature=specs/features/honest-mutation.feature::open_report returns the arguments unchanged and touches nothing without the report option -> test=python/honest-mutation/conformance/probe_open_report_untouched.py::probe_open_report_untouched
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::open_report -> feature=specs/features/honest-mutation.feature::open_report opens a valid request through begin_report -> test=python/honest-mutation/conformance/probe_open_report_valid.py::probe_open_report_valid
# hd: open_report
def open_report(args, root, bounds):
    return begin_report(args, root, bounds)


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::finish_report -> feature=specs/features/honest-mutation.feature::finish_report keeps the legacy gate status when no report was requested -> test=python/honest-mutation/conformance/probe_finish_report_not_requested.py::probe_finish_report_not_requested
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::finish_report -> feature=specs/features/honest-mutation.feature::finish_report returns 3 when the requested report cannot be written, for a passed and a failed gate -> test=python/honest-mutation/conformance/probe_finish_report_unwritable.py::probe_finish_report_unwritable
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::finish_report -> feature=specs/features/honest-mutation.feature::finish_report returns the gate status when the requested report is written in full -> test=python/honest-mutation/conformance/probe_finish_report_written.py::probe_finish_report_written
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::finish_report -> feature=specs/features/honest-mutation.feature::finish_report keeps the publication status when its notice is lost -> test=python/honest-mutation/conformance/probe_finish_report_notice_lost.py::probe_finish_report_notice_lost
# hd: finish_report
def finish_report(session, capture):
    return publish_report(session, capture)


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::main -> feature=specs/features/honest-mutation.feature::main returns the status of each comparison answer -> test=python/honest-mutation/conformance/probe_main_statuses.py::probe_main_statuses
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::main -> feature=specs/features/honest-mutation.feature::main returns 3 for wrong arguments -> test=python/honest-mutation/conformance/probe_main_wrong_arguments.py::probe_main_wrong_arguments
# hd: main
def main(argv):
    return compare_files(argv)


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::begin_report -> feature=specs/features/honest-mutation.feature::begin_report does not keep a failed first write -> test=python/honest-mutation/conformance/probe_begin_report_first_write.py::probe_begin_report_first_write
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::begin_report -> feature=specs/features/honest-mutation.feature::begin_report calls no reader or writer for an invalid request -> test=python/honest-mutation/conformance/probe_begin_report_invalid.py::probe_begin_report_invalid
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::begin_report -> feature=specs/features/honest-mutation.feature::begin_report writes no placeholder for a malformed set-aside record -> test=python/honest-mutation/conformance/probe_begin_report_malformed.py::probe_begin_report_malformed
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::begin_report -> feature=specs/features/honest-mutation.feature::begin_report freezes the inputs and replaces an older report with an incomplete placeholder -> test=python/honest-mutation/conformance/probe_begin_report_placeholder.py::probe_begin_report_placeholder
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::begin_report -> feature=specs/features/honest-mutation.feature::begin_report records an unreadable input as the session fault without stopping the gate -> test=python/honest-mutation/conformance/probe_begin_report_unreadable.py::probe_begin_report_unreadable
# hd: begin_report
def begin_report(args, root, bounds):
    request = parse_report_option(args)
    session = {"request": request, "root": root, "bounds": bounds, "frozen": None, "fault": request["fault"]}
    match (request["requested"], request["fault"]):
        case (True, None):
            module = request["selectors"][0].partition(":")[0]
            files = read_run_files(root, module)
        case _:
            return session
    match files["fault"]:
        case None:
            trees = read_trees(files, module)
            frozen = freeze_inputs(request, files, read_runtime(), trees)
        case fault:
            return {**session, "fault": fault}
    match frozen["approvals"]:
        case None:
            return {**session, "fault": {"problem": "set_aside_malformed", "remedy": "make conformance/mutants_setaside.json a JSON object of unique keys with string values"}}
    # Only the final write decides the status, so this result is not kept.
    write_report(request["path"], encode_report(placeholder_report(frozen, bounds)))
    return {**session, "frozen": frozen}


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::publish_report -> feature=specs/features/honest-mutation.feature::publish_report reports a failed final write apart from the gate verdict -> test=python/honest-mutation/conformance/probe_publish_report_failed_write.py::probe_publish_report_failed_write
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::publish_report -> feature=specs/features/honest-mutation.feature::publish_report rereads the inputs and writes the final report over the placeholder -> test=python/honest-mutation/conformance/probe_publish_report_final.py::probe_publish_report_final
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::publish_report -> feature=specs/features/honest-mutation.feature::publish_report calls nothing else when no report was requested -> test=python/honest-mutation/conformance/probe_publish_report_not_requested.py::probe_publish_report_not_requested
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::publish_report -> feature=specs/features/honest-mutation.feature::publish_report prints the notice and returns 3 for a session fault -> test=python/honest-mutation/conformance/probe_publish_report_session_fault.py::probe_publish_report_session_fault
# hd: publish_report
def publish_report(session, capture):
    match (session["request"]["requested"], session["fault"]):
        case (False, _):
            return capture["gate_status"]
        case (True, None):
            frozen = session["frozen"]
        case (True, fault):
            write_notice(fault)
            return report_status(session, capture["gate_status"], {"written": False, "fault": fault})
    after = read_run_files(session["root"], frozen["module"])
    entries = apply_approvals(build_entries(frozen, capture["changes"]), capture["changes"], frozen["approvals"])
    report = assemble_report(frozen, after, session["bounds"], capture, entries)
    result = write_report(session["request"]["path"], encode_report(report))
    write_notice(result["fault"])
    return report_status(session, capture["gate_status"], result)


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_files -> feature=specs/features/honest-mutation.feature::compare_files reads the two reports and writes the comparison -> test=python/honest-mutation/conformance/probe_compare_files_reads_two_and_writes.py::probe_compare_files_reads_two_and_writes
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_files -> feature=specs/features/honest-mutation.feature::compare_files refuses wrong arguments without reading a file -> test=python/honest-mutation/conformance/probe_compare_files_wrong_arguments.py::probe_compare_files_wrong_arguments
# hd: compare_files
def compare_files(argv):
    args = parse_compare_args(argv)
    match args["fault"]:
        case None:
            earlier = decode_report(read_report(args["earlier"]))
            later = decode_report(read_report(args["later"]))
        case fault:
            write_notice(fault)
            return 3
    comparison = compare_reports(earlier, later)
    result = write_comparison(encode_comparison(comparison))
    write_notice(result["fault"])
    return comparison_status(comparison, result)


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files reports an absent set-aside record as NOTHING without a fault -> test=python/honest-mutation/conformance/probe_read_run_files_absent_record.py::probe_read_run_files_absent_record
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files reads exactly the declared run inputs as bytes -> test=python/honest-mutation/conformance/probe_read_run_files_all.py::probe_read_run_files_all
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files carries each identified parser binary under a path-free role label -> test=python/honest-mutation/conformance/probe_read_run_files_artifacts.py::probe_read_run_files_artifacts
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files skips an absent listed runner or grammar source and faults an unreadable one -> test=python/honest-mutation/conformance/probe_read_run_files_listed_sources.py::probe_read_run_files_listed_sources
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files gives input_unreadable for a present set-aside record that cannot be read -> test=python/honest-mutation/conformance/probe_read_run_files_locked_record.py::probe_read_run_files_locked_record
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files holds the exact bytes and the defect of a set-aside record that is not JSON -> test=python/honest-mutation/conformance/probe_read_run_files_present_record.py::probe_read_run_files_present_record
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files decodes the set-aside record without judging its shape -> test=python/honest-mutation/conformance/probe_read_run_files_record_shapes.py::probe_read_run_files_record_shapes
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files lists a required parser binary it cannot identify as unverified and not as a fault -> test=python/honest-mutation/conformance/probe_read_run_files_required_unverified.py::probe_read_run_files_required_unverified
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files records an unreadable parser binary that is not required as unknown -> test=python/honest-mutation/conformance/probe_read_run_files_unknown_binding.py::probe_read_run_files_unknown_binding
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files turns an unreadable input into a fault without exception text -> test=python/honest-mutation/conformance/probe_read_run_files_unreadable.py::probe_read_run_files_unreadable
# hd: read_run_files
def read_run_files(root, module):
    aside = f"honest-{module}/conformance/mutants_setaside.json"
    contents, kinds, unverified, set_aside, set_aside_read, fault = {}, {}, [], None, None, None
    # honest_parse is imported above, so the parser bindings it loads are in sys.modules.
    loaded = {name: getattr(item, "__file__", None) or "" for name, item in filter(lambda row: row[0].partition(".")[0] == "tree_sitter" or row[0].startswith("tree_sitter_"), list(sys.modules.items()))}
    binaries = dict(filter(lambda row: row[1].endswith(tuple(importlib.machinery.EXTENSION_SUFFIXES)), loaded.items()))
    required = ("tree_sitter._binding", "tree_sitter_python._binding")
    for name in sorted(binaries.keys() | set(required)):
        label = f"artifact:{name}"
        try:
            with open(binaries[name], "rb") as handle:
                contents[label] = handle.read()
            kinds[label] = "parser_artifact"
        except (OSError, KeyError):  # KeyError: a required name that is not loaded as a compiled file
            match name in required:
                case True:
                    unverified.append(label)
                case False:
                    kinds[label] = "parser_artifact"
    try:
        top = os.listdir(root)
        packages = filter(lambda name: name.startswith("honest-") and os.path.isdir(os.path.join(root, name, "src")), top)
        pending = [(f"{name}/src", "loaded_source", "python") for name in packages] + [(f"honest-{module}/conformance", "suite", "suite")]
        found = {f"honest-{module}/pyproject.toml": "configuration", "pyproject.toml": "configuration", "uv.lock": "configuration"}
        found.update(dict.fromkeys(filter(lambda name: name == "mutate.py" or (name.startswith("mutate_") and name.endswith(".py") and os.path.isfile(os.path.join(root, name))), top), "loaded_source"))
        for grammar in filter(lambda name: name in ("tree-sitter-honest-hd", "tree-sitter-honest-jinja"), top):
            # The directory is listed so that an unreadable one raises instead of looking empty.
            with os.scandir(os.path.join(root, grammar)) as listing:
                for item in listing:
                    match item.name:
                        case "grammar.js" | "setup.py" | "pyproject.toml":
                            found[f"{grammar}/{item.name}"] = "loaded_source"
                        case "src" | "bindings":
                            pending.append((f"{grammar}/{item.name}", "loaded_source", "grammar"))
        # Directories are listed one by one so that an unreadable one raises instead of being skipped.
        while pending:
            directory, kind, rule = pending.pop()
            with os.scandir(os.path.join(root, directory)) as listing:
                for item in listing:
                    path = f"{directory}/{item.name}"
                    compiled = item.name.endswith((".so", ".pyd", ".o"))
                    match (item.is_dir(follow_symlinks=False), rule):
                        case (True, "python"):
                            pending.append((path, kind, rule))
                        case (True, _):
                            pending.extend((below, kind, rule) for below in filter(lambda below: not below.endswith("/__pycache__"), [path]))
                        case (False, "suite"):
                            found[path] = kind
                        case (False, "grammar"):
                            found.update(dict.fromkeys(filter(lambda _: not compiled, [path]), kind))
                        case (False, "python"):
                            role = {True: "mutated_source", False: kind}[path.startswith(f"honest-{module}/src/honest_{module}/")]
                            found.update(dict.fromkeys(filter(lambda below: below.endswith(".py"), [path]), role))
        found.pop(aside, None)
        for path, kind in sorted(found.items()):
            with open(os.path.join(root, path), "rb") as handle:
                contents[path] = handle.read()
            kinds[path] = kind
        try:
            with open(os.path.join(root, aside), "rb") as handle:
                set_aside = handle.read()
            contents[aside], kinds[aside] = set_aside, "set_aside"
        except FileNotFoundError:
            set_aside = None  # the one optional input is absent
    except OSError:
        fault = {"problem": "input_unreadable", "remedy": "restore every run input and its read permission"}
    match set_aside:
        case None:
            pass
        case data:
            repeats = []
            try:
                # parse_constant=int refuses NaN and Infinity, which are not JSON.
                value = json.loads(data.decode("utf-8"), object_pairs_hook=lambda pairs: repeats.append(len(pairs) - len(dict(pairs))) or dict(pairs), parse_constant=int)
                defect = {True: "repeated_key", False: None}[any(repeats)]
            except UnicodeDecodeError:
                defect = "not_utf8"
            except ValueError:
                defect = "not_json"
            except RecursionError:
                defect = "too_deep"
            match defect:
                case None:
                    set_aside_read = {"value": value, "defect": None}
                case _:
                    set_aside_read = {"value": None, "defect": defect}
    return {"contents": contents, "kinds": kinds, "set_aside": set_aside, "set_aside_read": set_aside_read, "unverified_artifacts": unverified, "fault": fault}


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_trees -> feature=specs/features/honest-mutation.feature::read_trees gives a clean root for each source of the module under test -> test=python/honest-mutation/conformance/probe_read_trees_clean.py::probe_read_trees_clean
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_trees -> feature=specs/features/honest-mutation.feature::read_trees gives a gap and no root for a source that does not parse cleanly -> test=python/honest-mutation/conformance/probe_read_trees_gaps.py::probe_read_trees_gaps
# hd: read_trees
def read_trees(files, module):
    trees = {}
    for path in filter(lambda path: path.startswith(f"honest-{module}/src/honest_{module}/") and path.endswith(".py"), sorted(files["contents"])):
        source = files["contents"][path]
        try:
            source.decode("utf-8")
        except UnicodeDecodeError:
            trees[path] = {"root": None, "gap": "not_utf8"}
            continue
        match parse(source, "python"):
            case {"err": _}:
                trees[path] = {"root": None, "gap": "parse_failure"}
            case tree:
                trees[path] = {True: {"root": None, "gap": "syntax_error"}, False: {"root": tree.root_node, "gap": None}}[tree.root_node.has_error]
    return trees


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_runtime -> feature=specs/features/honest-mutation.feature::read_runtime returns the interpreter identity -> test=python/honest-mutation/conformance/probe_read_runtime_identity.py::probe_read_runtime_identity
# hd: read_runtime
def read_runtime():
    return {"implementation": sys.implementation.name, "version": "%d.%d.%d" % sys.version_info[:3]}


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_report -> feature=specs/features/honest-mutation.feature::read_report returns the bytes of a readable report and NOTHING otherwise -> test=python/honest-mutation/conformance/probe_read_report_bytes_or_nothing.py::probe_read_report_bytes_or_nothing
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_report -> feature=specs/features/honest-mutation.feature::read_report names the defect of external report bytes without raising -> test=python/honest-mutation/conformance/probe_read_report_defects.py::probe_read_report_defects
# hd: read_report
def read_report(path):
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        return {"data": None, "document": None}
    repeats = []
    try:
        # parse_constant=int refuses NaN and Infinity, which are not JSON.
        value = json.loads(data.decode("utf-8"), object_pairs_hook=lambda pairs: repeats.append(len(pairs) - len(dict(pairs))) or dict(pairs), parse_constant=int)
        defect = {True: "repeated_key", False: None}[any(repeats)]
    except UnicodeDecodeError:
        defect = "not_utf8"
    except ValueError:
        defect = "not_json"
    except RecursionError:
        defect = "too_deep"
    match defect:
        case None:
            return {"data": data, "document": {"value": value, "defect": None}}
        case _:
            return {"data": data, "document": {"value": None, "defect": defect}}


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_report_option -> feature=specs/features/honest-mutation.feature::parse_report_option leaves arguments without the option unchanged -> test=python/honest-mutation/conformance/probe_parse_report_option_absent.py::probe_parse_report_option_absent
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_report_option -> feature=specs/features/honest-mutation.feature::parse_report_option separates one accepted option from one selector -> test=python/honest-mutation/conformance/probe_parse_report_option_accepted.py::probe_parse_report_option_accepted
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_report_option -> feature=specs/features/honest-mutation.feature::parse_report_option faults the bare option -> test=python/honest-mutation/conformance/probe_parse_report_option_bare.py::probe_parse_report_option_bare
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_report_option -> feature=specs/features/honest-mutation.feature::parse_report_option faults an empty or repeated option and a wrong selector count -> test=python/honest-mutation/conformance/probe_parse_report_option_faults.py::probe_parse_report_option_faults
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_report_option -> feature=specs/features/honest-mutation.feature::parse_report_option faults a path holding a NUL character -> test=python/honest-mutation/conformance/probe_parse_report_option_nul.py::probe_parse_report_option_nul
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_report_option -> feature=specs/features/honest-mutation.feature::parse_report_option reports bad_option ahead of selector_count -> test=python/honest-mutation/conformance/probe_parse_report_option_precedence.py::probe_parse_report_option_precedence
# hd: parse_report_option
def parse_report_option(args):
    options = list(filter(lambda arg: arg.startswith("--evidence-report"), args))
    selectors = list(filter(lambda arg: not arg.startswith("--evidence-report"), args))
    name, _, path = "".join(options[:1]).partition("=")
    refused = {"requested": True, "path": None, "selectors": selectors}
    match (len(options), name == "--evidence-report" and path != "" and "\0" not in path, len(selectors)):
        case (0, _, _):
            return {"requested": False, "path": None, "selectors": selectors, "fault": None}
        case (1, True, 1):
            return {"requested": True, "path": path, "selectors": selectors, "fault": None}
        case (1, True, _):
            return {**refused, "fault": {"problem": "selector_count", "remedy": "name exactly one module or module:filename-substring"}}
        case _:
            return {**refused, "fault": {"problem": "bad_option", "remedy": "give --evidence-report=PATH exactly once"}}


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::freeze_inputs -> feature=specs/features/honest-mutation.feature::freeze_inputs gives empty approvals for an absent set-aside record -> test=python/honest-mutation/conformance/probe_freeze_inputs_absent_record.py::probe_freeze_inputs_absent_record
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::freeze_inputs -> feature=specs/features/honest-mutation.feature::freeze_inputs digests every input and lists every source unit of the module -> test=python/honest-mutation/conformance/probe_freeze_inputs_digests.py::probe_freeze_inputs_digests
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::freeze_inputs -> feature=specs/features/honest-mutation.feature::freeze_inputs gives NOTHING approvals for a malformed set-aside record -> test=python/honest-mutation/conformance/probe_freeze_inputs_malformed_record.py::probe_freeze_inputs_malformed_record
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::freeze_inputs -> feature=specs/features/honest-mutation.feature::freeze_inputs records NOTHING definitions for a unit without a clean root -> test=python/honest-mutation/conformance/probe_freeze_inputs_unclean_unit.py::probe_freeze_inputs_unclean_unit
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::freeze_inputs -> feature=specs/features/honest-mutation.feature::freeze_inputs gives a null digest to a parser binary recorded as unknown -> test=python/honest-mutation/conformance/probe_freeze_inputs_unknown_artifact.py::probe_freeze_inputs_unknown_artifact
# hd: freeze_inputs
def freeze_inputs(request, files, runtime, trees):
    module, _, only = request["selectors"][0].partition(":")
    digests = {path: hashlib.sha256(data).hexdigest() for path, data in files["contents"].items()}
    sources = filter(lambda path: path.startswith(f"honest-{module}/src/honest_{module}/") and path.endswith(".py"), sorted(digests))
    units = []
    for path in sources:
        match trees[path]["root"]:
            case None:
                definitions = None
            case root:
                definitions = list_definitions(files["contents"][path], root)
        units.append({"path": path, "sha256": digests[path], "in_scope": only in path.rpartition("/")[2], "definitions": definitions})
    engine = [[path, digests[path]] for path in filter(lambda path: path.startswith("honest-test/src/honest_test/") and path.endswith(".py"), sorted(digests))]
    match files["set_aside_read"]:
        case None:
            approvals = {}
        case {"defect": None, "value": dict() as record}:
            approvals = record
            for text in (*record.keys(), *record.values()):
                match text:
                    case str():
                        match any("\ud800" <= char <= "\udfff" for char in text):
                            case True:
                                approvals = None
                    case _:
                        approvals = None
        case _:
            approvals = None
    return {
        "module": module,
        "only": only or None,
        "files": [{"path": path, "kind": files["kinds"][path], "sha256": digests.get(path)} for path in sorted(files["kinds"])],
        "units": units,
        "generator_sha256": hashlib.sha256(json.dumps(engine, separators=(",", ":")).encode("utf-8")).hexdigest(),
        "runtime": runtime,
        "dependency_sha256": digests["uv.lock"],
        "approvals": approvals,
        "unverified_artifacts": files["unverified_artifacts"],
    }


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::list_definitions -> feature=specs/features/honest-mutation.feature::list_definitions lists every function and class definition with its span and digest -> test=python/honest-mutation/conformance/probe_list_definitions_spans.py::probe_list_definitions_spans
# hd: list_definitions
def list_definitions(source, root):
    nodes = filter(lambda node: node.type in ("function_definition", "class_definition"), walk(root))
    return [{"sha256": hashlib.sha256(source[node.start_byte:node.end_byte]).hexdigest(), "span": {"start_byte": node.start_byte, "end_byte": node.end_byte}} for node in nodes]


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::build_entries -> feature=specs/features/honest-mutation.feature::build_entries keeps the full inventory in the order given -> test=python/honest-mutation/conformance/probe_build_entries_inventory.py::probe_build_entries_inventory
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::build_entries -> feature=specs/features/honest-mutation.feature::build_entries gives a located change a span identity and an anchor in the smallest definition -> test=python/honest-mutation/conformance/probe_build_entries_located.py::probe_build_entries_located
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::build_entries -> feature=specs/features/honest-mutation.feature::build_entries gives no anchor in a unit with NOTHING definitions -> test=python/honest-mutation/conformance/probe_build_entries_unclean_unit.py::probe_build_entries_unclean_unit
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::build_entries -> feature=specs/features/honest-mutation.feature::build_entries still lists a change in a unit that was not frozen -> test=python/honest-mutation/conformance/probe_build_entries_unfrozen_unit.py::probe_build_entries_unfrozen_unit
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::build_entries -> feature=specs/features/honest-mutation.feature::build_entries never estimates a span for unlocated changes and lists equal ones separately -> test=python/honest-mutation/conformance/probe_build_entries_unlocated.py::probe_build_entries_unlocated
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::build_entries -> feature=specs/features/honest-mutation.feature::build_entries keeps a worker failure as undecided with harness_fault -> test=python/honest-mutation/conformance/probe_build_entries_worker_failure.py::probe_build_entries_worker_failure
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::build_entries -> feature=specs/features/honest-mutation.feature::build_entries carries the law -> test=python/honest-mutation/conformance/probe_build_entries_carries_the_law.py::probe_build_entries_carries_the_law
# hd: build_entries
def build_entries(frozen, changes):
    units = {unit["path"]: unit for unit in frozen["units"]}
    entries = []
    for change in changes:
        match change["unit"] in units:
            case True:
                unit = units[change["unit"]]
            case False:
                unit = {"sha256": None, "definitions": None}
        identity = {"unit": change["unit"], "unit_sha256": unit["sha256"], "change_kind": change["change_kind"], "span": change["span"], "generator_evidence_sha256": None}
        for field in ("original", "replacement"):
            match change[field]:
                case None:
                    identity[f"{field}_sha256"] = None
                case text:
                    identity[f"{field}_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        anchor = None
        match change["span"]:
            case None:
                identity["generator_evidence_sha256"] = digest_generator_evidence(change)
            case {"start_byte": start, "end_byte": end}:
                around = filter(lambda item: item["span"]["start_byte"] <= start and end <= item["span"]["end_byte"], unit["definitions"] or [])
                for definition in sorted(around, key=lambda item: item["span"]["end_byte"] - item["span"]["start_byte"])[:1]:
                    base = definition["span"]["start_byte"]
                    anchor = {"definition_sha256": definition["sha256"], "span": {"start_byte": start - base, "end_byte": end - base}}
        entries.append({"identity": identity, "anchor": anchor, "observation": change["observation"], "cause": change["cause"], "approval": None, "shared_run": change.get("shared_run"), "law": change["law"]})
    return entries


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::digest_generator_evidence -> feature=specs/features/honest-mutation.feature::digest_generator_evidence length-prefixes present values and marks absent ones -> test=python/honest-mutation/conformance/probe_digest_generator_evidence_framing.py::probe_digest_generator_evidence_framing
# hd: digest_generator_evidence
def digest_generator_evidence(change):
    digest = hashlib.sha256()
    for field in ("change_kind", "location", "original", "replacement"):
        match change[field]:
            case None:
                digest.update(b"\x00")
            case text:
                data = text.encode("utf-8")
                digest.update(b"\x01" + len(data).to_bytes(8, "big") + data)
    return digest.hexdigest()


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::apply_approvals -> feature=specs/features/honest-mutation.feature::apply_approvals marks a recorded change by the reason digest only -> test=python/honest-mutation/conformance/probe_apply_approvals_digest.py::probe_apply_approvals_digest
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::apply_approvals -> feature=specs/features/honest-mutation.feature::apply_approvals marks a harness fault without excusing it -> test=python/honest-mutation/conformance/probe_apply_approvals_harness_fault.py::probe_apply_approvals_harness_fault
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::apply_approvals -> feature=specs/features/honest-mutation.feature::apply_approvals assigns no identifier from the present record -> test=python/honest-mutation/conformance/probe_apply_approvals_no_identifier.py::probe_apply_approvals_no_identifier
# hd: apply_approvals
def apply_approvals(entries, changes, approvals):
    marked = []
    for entry, change in zip(entries, changes, strict=True):
        match approvals.get(change["label"]):
            case None:
                marked.append(entry)
            case reason:
                marked.append({**entry, "approval": {"reason_sha256": hashlib.sha256(reason.encode("utf-8")).hexdigest()}})
    return marked


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::placeholder_report -> feature=specs/features/honest-mutation.feature::placeholder_report is incomplete with no entries, baseline or verdict -> test=python/honest-mutation/conformance/probe_placeholder_report_incomplete.py::probe_placeholder_report_incomplete
# hd: placeholder_report
def placeholder_report(frozen, bounds):
    return {
        "format_major": 1, "format_minor": 1, "complete": False, "incomplete_cause": "interrupted", "baseline": None,
        "module": frozen["module"], "only": frozen["only"], "files": frozen["files"], "units": frozen["units"],
        "generator_sha256": frozen["generator_sha256"], "runtime": frozen["runtime"], "dependency_sha256": frozen["dependency_sha256"],
        "bounds": bounds, "unverified_artifacts": frozen["unverified_artifacts"], "units_without_inventory": [], "entries": [], "unmatched_approvals": [], "gate_verdict": None,
    }


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report reports a complete run with the gate verdict in its own field -> test=python/honest-mutation/conformance/probe_assemble_report_complete.py::probe_assemble_report_complete
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report stays complete for equal unlocated entries -> test=python/honest-mutation/conformance/probe_assemble_report_equal_unlocated.py::probe_assemble_report_equal_unlocated
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report treats an added or removed input file as changed inputs -> test=python/honest-mutation/conformance/probe_assemble_report_file_set.py::probe_assemble_report_file_set
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report takes the first cause that applies -> test=python/honest-mutation/conformance/probe_assemble_report_first_cause.py::probe_assemble_report_first_cause
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report names an unreadable inventory and estimates nothing -> test=python/honest-mutation/conformance/probe_assemble_report_inventory.py::probe_assemble_report_inventory
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report gives an incomplete run with status 0 no verdict -> test=python/honest-mutation/conformance/probe_assemble_report_no_verdict.py::probe_assemble_report_no_verdict
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report ranks an unreadable second read after the inventory and before changed inputs -> test=python/honest-mutation/conformance/probe_assemble_report_read_rank.py::probe_assemble_report_read_rank
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report finds a repeated identity across differing generator evidence and keeps every entry -> test=python/honest-mutation/conformance/probe_assemble_report_repeated_identity.py::probe_assemble_report_repeated_identity
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report separates an unreadable second read from changed inputs -> test=python/honest-mutation/conformance/probe_assemble_report_second_read.py::probe_assemble_report_second_read
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report is incomplete for a change or unparsed path in a unit that was not frozen -> test=python/honest-mutation/conformance/probe_assemble_report_unfrozen_unit.py::probe_assemble_report_unfrozen_unit
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report lists set-aside records that match no entry by digest -> test=python/honest-mutation/conformance/probe_assemble_report_unmatched.py::probe_assemble_report_unmatched
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report names an unverified artifact as the cause and keeps the observed verdict -> test=python/honest-mutation/conformance/probe_assemble_report_unverified.py::probe_assemble_report_unverified
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report leaves unverified labels out of the changed-input comparison -> test=python/honest-mutation/conformance/probe_assemble_report_unverified_labels.py::probe_assemble_report_unverified_labels
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report ranks an unverified artifact below every other cause -> test=python/honest-mutation/conformance/probe_assemble_report_unverified_rank.py::probe_assemble_report_unverified_rank
# hd: assemble_report
def assemble_report(frozen, after, bounds, capture, entries):
    unverified = sorted(set(frozen["unverified_artifacts"]) | set(after["unverified_artifacts"]))
    before = {item["path"]: item["sha256"] for item in filter(lambda item: item["path"] not in unverified, frozen["files"])}
    now = {}
    for path in filter(lambda path: path not in unverified, after["kinds"]):
        match after["contents"].get(path):
            case None:
                now[path] = None
            case data:
                now[path] = hashlib.sha256(data).hexdigest()
    unit_digests = {unit["path"]: unit["sha256"] for unit in frozen["units"]}
    named = {change["unit"] for change in capture["changes"]} | set(capture["unparsed"])
    located = [json.dumps([entry["identity"][name] for name in _LOCATED_IDENTITY], sort_keys=True) for entry in filter(lambda entry: entry["identity"]["span"] is not None, entries)]
    # In the declared order: the first that applies wins.
    causes = (
        (capture["stopped"] is not None, capture["stopped"]),
        (capture["baseline"] == "failed", "baseline_failed"),
        (capture["baseline"] == "undecided", "baseline_undecided"),
        (bool(capture["unparsed"]), "inventory_unavailable"),
        (after["fault"] is not None, "harness_fault"),
        (before != now or not named <= unit_digests.keys(), "inputs_changed"),
        (len(set(located)) != len(located), "harness_fault"),
        (any(entry["observation"] == "not_run" for entry in entries), "interrupted"),
        (bool(unverified), "artifact_identity_unverified"),
    )
    cause = next((name for _, name in filter(lambda row: row[0], causes)), None)
    match (capture["gate_status"], cause):
        case (0, None | "artifact_identity_unverified"):
            verdict = "passed"
        case (0, _):
            verdict = None
        case _:
            verdict = "failed"
    labels = {change["label"] for change in capture["changes"]}
    unmatched = filter(lambda row: row[0] not in labels, sorted(frozen["approvals"].items()))
    return {
        "format_major": 1,
        "format_minor": 1,
        "complete": cause is None,
        "incomplete_cause": cause,
        "baseline": capture["baseline"],
        "module": frozen["module"],
        "only": frozen["only"],
        "files": frozen["files"],
        "units": frozen["units"],
        "generator_sha256": frozen["generator_sha256"],
        "runtime": frozen["runtime"],
        "dependency_sha256": frozen["dependency_sha256"],
        "bounds": bounds,
        "unverified_artifacts": unverified,
        "units_without_inventory": [{"path": path, "sha256": unit_digests.get(path)} for path in capture["unparsed"]],
        "entries": entries,
        "unmatched_approvals": [{"reason_sha256": hashlib.sha256(reason.encode("utf-8")).hexdigest()} for _, reason in unmatched],
        "gate_verdict": verdict,
    }


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::encode_report -> feature=specs/features/honest-mutation.feature::encode_report writes canonical JSON bytes -> test=python/honest-mutation/conformance/probe_encode_report_canonical.py::probe_encode_report_canonical
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::encode_report -> feature=specs/features/honest-mutation.feature::encode_report writes the law -> test=python/honest-mutation/conformance/probe_encode_report_writes_the_law.py::probe_encode_report_writes_the_law
# hd: encode_report
def encode_report(report):
    document = dict(report)
    document["format"] = {"major": document.pop("format_major"), "minor": document.pop("format_minor")}
    return (json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False) + "\n").encode("utf-8")


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::report_status -> feature=specs/features/honest-mutation.feature::report_status returns the gate status or 3 -> test=python/honest-mutation/conformance/probe_report_status_cases.py::probe_report_status_cases
# hd: report_status
def report_status(session, gate_status, result):
    match (session["request"]["requested"], session["fault"], result["written"]):
        case (False, _, _) | (True, None, True):
            return gate_status
        case _:
            return 3


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_compare_args -> feature=specs/features/honest-mutation.feature::parse_compare_args accepts exactly compare and two paths -> test=python/honest-mutation/conformance/probe_parse_compare_args_exact_shape.py::probe_parse_compare_args_exact_shape
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_compare_args -> feature=specs/features/honest-mutation.feature::parse_compare_args refuses a path holding a NUL character -> test=python/honest-mutation/conformance/probe_parse_compare_args_nul.py::probe_parse_compare_args_nul
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_compare_args -> feature=specs/features/honest-mutation.feature::parse_compare_args refuses an argv too short to name two paths -> test=python/honest-mutation/conformance/probe_parse_compare_args_too_short.py::probe_parse_compare_args_too_short
# hd: parse_compare_args
def parse_compare_args(argv):
    match argv:
        case ["compare", earlier, later]:
            usable = "\0" not in earlier + later
        case _:
            usable = False
    match usable:
        case True:
            return {"earlier": argv[1], "later": argv[2], "fault": None}
        case _:
            return {"earlier": None, "later": None, "fault": {"problem": "bad_arguments", "remedy": "run compare EARLIER LATER"}}


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report refuses records that contradict an unverified artifact -> test=python/honest-mutation/conformance/probe_decode_report_artifact_contradictions.py::probe_decode_report_artifact_contradictions
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report reads a passed artifact-unverified report and a null parser artifact digest -> test=python/honest-mutation/conformance/probe_decode_report_artifact_passed.py::probe_decode_report_artifact_passed
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report digests the exact bytes read, also for a refused document -> test=python/honest-mutation/conformance/probe_decode_report_digest_of_bytes.py::probe_decode_report_digest_of_bytes
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report refuses a complete report with two located entries of one identity -> test=python/honest-mutation/conformance/probe_decode_report_duplicate_identity.py::probe_decode_report_duplicate_identity
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report gives no digest when no bytes were read -> test=python/honest-mutation/conformance/probe_decode_report_no_bytes.py::probe_decode_report_no_bytes
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report accepts null definitions and keeps null unit digests to incomplete reports -> test=python/honest-mutation/conformance/probe_decode_report_nullable_digests.py::probe_decode_report_nullable_digests
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report refuses unreadable and invalid documents -> test=python/honest-mutation/conformance/probe_decode_report_refusals.py::probe_decode_report_refusals
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report keeps repeats in a report incomplete for another cause -> test=python/honest-mutation/conformance/probe_decode_report_repeat_other_cause.py::probe_decode_report_repeat_other_cause
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report refuses a repeated identity whatever the entries' other values -> test=python/honest-mutation/conformance/probe_decode_report_repeat_other_values.py::probe_decode_report_repeat_other_values
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report refuses a surrogate code point in any string -> test=python/honest-mutation/conformance/probe_decode_report_surrogate.py::probe_decode_report_surrogate
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report reads a valid report and ignores unknown fields of a later minor version -> test=python/honest-mutation/conformance/probe_decode_report_valid_and_later_minor.py::probe_decode_report_valid_and_later_minor
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report refuses bytes with no document or a document that is no object -> test=python/honest-mutation/conformance/probe_decode_report_no_object.py::probe_decode_report_no_object
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report accepts a report without the law -> test=python/honest-mutation/conformance/probe_decode_report_accepts_a_report_without_the_law.py::probe_decode_report_accepts_a_report_without_the_law
# hd: decode_report
def decode_report(read):
    match read["data"]:
        case None:
            return {"report": None, "sha256": None}
        case data:
            refused = {"report": None, "sha256": hashlib.sha256(data).hexdigest()}
    match read["document"]:
        case {"defect": None, "value": document}:
            pass
        case _:
            return refused
    # Every string counts, also in fields that are otherwise ignored.
    strings = [document]
    while strings:
        match strings.pop():
            case dict() as record:
                strings.extend(record.keys())
                strings.extend(record.values())
            case list() as items:
                strings.extend(items)
            case str() as text:
                match any("\ud800" <= char <= "\udfff" for char in text):
                    case True:
                        return refused
    holder = {}
    pending = [(document, _DOCUMENT, holder, "report")]
    while pending:
        value, shape, target, key = pending.pop()
        match (shape, value):
            case (dict(), dict()):
                match shape.keys() - _MAY_BE_ABSENT <= value.keys():
                    case False:
                        return refused
                target[key] = {}
                pending.extend((value.get(name), inner, target[key], name) for name, inner in shape.items())
            case (("maybe", _), None):
                target[key] = None
            case (("maybe", inner), _):
                pending.append((value, inner, target, key))
            case (("list", inner), list()):
                target[key] = [None] * len(value)
                pending.extend((item, inner, target[key], position) for position, item in enumerate(value))
            case (("word", words), str()):
                match value in words:
                    case False:
                        return refused
                target[key] = value
            case ("int", bool()):
                return refused
            case ("int", int()) | ("str", str()) | ("bool", bool()):
                target[key] = value
            case _:
                return refused
    report = holder["report"]
    version = report.pop("format")
    report["format_major"], report["format_minor"] = version["major"], version["minor"]
    complete, cause = report["complete"], report["incomplete_cause"]
    artifact = cause == "artifact_identity_unverified"
    located = [json.dumps([entry["identity"][name] for name in _LOCATED_IDENTITY], sort_keys=True) for entry in filter(lambda entry: entry["identity"]["span"] is not None, report["entries"])]
    contradictions = (
        version["major"] != 1,
        complete and bool(report["unverified_artifacts"]),
        artifact and not report["unverified_artifacts"],
        not complete and not artifact and report["gate_verdict"] == "passed",
        any(item["sha256"] is None and item["kind"] != "parser_artifact" for item in report["files"]),
        complete and any(entry["identity"]["unit_sha256"] is None for entry in report["entries"]),
        complete and any(unit["sha256"] is None for unit in report["units_without_inventory"]),
        (complete or artifact) and len(set(located)) != len(located),
    )
    match any(contradictions):
        case True:
            return refused
        case _:
            return {**refused, "report": report}


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports answers not_comparable for a passed report with an unverified artifact -> test=python/honest-mutation/conformance/probe_compare_reports_artifact_unverified.py::probe_compare_reports_artifact_unverified
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports answers unproven when two earlier entries compete for one later survivor -> test=python/honest-mutation/conformance/probe_compare_reports_competing_survivor.py::probe_compare_reports_competing_survivor
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports names each differing value and sorts by field -> test=python/honest-mutation/conformance/probe_compare_reports_difference_names.py::probe_compare_reports_difference_names
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports records differing inputs without making the reports not_comparable -> test=python/honest-mutation/conformance/probe_compare_reports_differences_do_not_block.py::probe_compare_reports_differences_do_not_block
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports lists differences for decoded reports it cannot compare -> test=python/honest-mutation/conformance/probe_compare_reports_differences_when_not_comparable.py::probe_compare_reports_differences_when_not_comparable
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports keeps an exact pair when other candidates stay ambiguous through the later rules -> test=python/honest-mutation/conformance/probe_compare_reports_exact_pair_survives_ambiguity.py::probe_compare_reports_exact_pair_survives_ambiguity
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports answers held only when every earlier caught entry is held -> test=python/honest-mutation/conformance/probe_compare_reports_held.py::probe_compare_reports_held
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports lists no differences when a report is missing -> test=python/honest-mutation/conformance/probe_compare_reports_missing_report.py::probe_compare_reports_missing_report
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports answers not_comparable for an absent or incomplete report or different modules -> test=python/honest-mutation/conformance/probe_compare_reports_not_comparable.py::probe_compare_reports_not_comparable
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports lists not_held in the order of the earlier entries -> test=python/honest-mutation/conformance/probe_compare_reports_not_held_order.py::probe_compare_reports_not_held_order
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports answers not_comparable for a report incomplete for a repeated identity -> test=python/honest-mutation/conformance/probe_compare_reports_repeated_identity.py::probe_compare_reports_repeated_identity
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports answers revived when any caught change now survives, even with better totals -> test=python/honest-mutation/conformance/probe_compare_reports_revived.py::probe_compare_reports_revived
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports gives unlocated entries to no rule -> test=python/honest-mutation/conformance/probe_compare_reports_unlocated.py::probe_compare_reports_unlocated
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports answers unproven for unknown and unaccounted entries -> test=python/honest-mutation/conformance/probe_compare_reports_unproven.py::probe_compare_reports_unproven
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports applies the exact, moved unit and moved definition rules in one comparison -> test=python/honest-mutation/conformance/probe_compare_reports_three_rules.py::probe_compare_reports_three_rules
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports ignores the law -> test=python/honest-mutation/conformance/probe_compare_reports_ignores_the_law.py::probe_compare_reports_ignores_the_law
# hd: compare_reports
def compare_reports(earlier, later):
    old, new = earlier["report"], later["report"]
    match (old, new):
        case (None, _) | (_, None):
            return {"answer": "not_comparable", "not_held": [], "differences": []}
    sides = []
    for report in (old, new):
        values = {"module": report["module"], "only": report["only"], "generator_sha256": report["generator_sha256"], "dependency_sha256": report["dependency_sha256"]}
        values.update({f"runtime.{name}": value for name, value in report["runtime"].items()})
        values.update({f"bounds.{name}": str(value) for name, value in report["bounds"].items()})
        values.update({f"file:{item['path']}": item["sha256"] for item in report["files"]})
        values.update({f"scope:{unit['path']}": {True: "in_scope", False: "left_out"}[unit["in_scope"]] for unit in report["units"]})
        sides.append(values)
    left, right = sides
    differing = filter(lambda field: left.get(field) != right.get(field), sorted(left.keys() | right.keys()))
    differences = [{"field": field, "earlier": left.get(field), "later": right.get(field)} for field in differing]
    match (old["complete"], new["complete"], old["module"] == new["module"]):
        case (True, True, True):
            caught = list(filter(lambda entry: entry["observation"] == "caught", old["entries"]))
        case _:
            return {"answer": "not_comparable", "not_held": [], "differences": differences}
    pairs = match_exact(caught, new["entries"])

    for match_remaining in (match_moved_unit, match_moved_definition):
        open_earlier = list(filter(lambda entry: entry["identity"] not in [pair["earlier"] for pair in pairs], caught))
        open_later = list(filter(lambda entry: entry not in [pair["later"] for pair in pairs], new["entries"]))
        pairs = pairs + match_remaining(open_earlier, open_later, old["units"], new["units"])
    verdicts = []
    for entry in caught:
        match list(filter(lambda pair: pair["earlier"] == entry["identity"], pairs)):
            case [pair, *_]:
                result = {"caught": "held", "survived": "revived", "undecided": "unknown", "unspliced": "unknown", "not_run": "unknown"}[pair["later"]["observation"]]
                verdicts.append({"identity": entry["identity"], "result": result, "rule": pair["rule"]})
            case []:
                verdicts.append({"identity": entry["identity"], "result": "unaccounted", "rule": None})
    not_held = list(filter(lambda verdict: verdict["result"] != "held", verdicts))
    results = {verdict["result"] for verdict in not_held}
    match ("revived" in results, bool(results)):
        case (True, _):
            answer = "revived"
        case (_, True):
            answer = "unproven"
        case _:
            answer = "held"
    return {"answer": answer, "not_held": not_held, "differences": differences}


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::match_exact -> feature=specs/features/honest-mutation.feature::match_exact pairs nothing when any identity value differs or a span is absent -> test=python/honest-mutation/conformance/probe_match_exact_any_difference.py::probe_match_exact_any_difference
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::match_exact -> feature=specs/features/honest-mutation.feature::match_exact pairs only candidates that are one to one -> test=python/honest-mutation/conformance/probe_match_exact_one_to_one.py::probe_match_exact_one_to_one
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::match_exact -> feature=specs/features/honest-mutation.feature::match_exact pairs located entries with six equal identity values -> test=python/honest-mutation/conformance/probe_match_exact_six_equal.py::probe_match_exact_six_equal
# hd: match_exact
def match_exact(earlier, later):
    groups = {}
    for side, entries in enumerate((earlier, later)):
        for entry in filter(lambda item: item["identity"]["span"] is not None, entries):
            identity = entry["identity"]
            key = json.dumps([identity[name] for name in _LOCATED_IDENTITY], sort_keys=True)
            groups.setdefault(key, ([], []))[side].append(entry)
    single = filter(lambda group: len(group[0]) == 1 and len(group[1]) == 1, groups.values())
    return [{"earlier": old["identity"], "later": new, "rule": "exact"} for (old,), (new,) in single]


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::match_moved_unit -> feature=specs/features/honest-mutation.feature::match_moved_unit pairs nothing when the unit digest is ambiguous or changed -> test=python/honest-mutation/conformance/probe_match_moved_unit_ambiguous_or_changed.py::probe_match_moved_unit_ambiguous_or_changed
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::match_moved_unit -> feature=specs/features/honest-mutation.feature::match_moved_unit relocates an entry whose unit moved unchanged -> test=python/honest-mutation/conformance/probe_match_moved_unit_relocates.py::probe_match_moved_unit_relocates
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::match_moved_unit -> feature=specs/features/honest-mutation.feature::match_moved_unit leaves two earlier entries that fit one later entry unpaired -> test=python/honest-mutation/conformance/probe_match_moved_unit_two_to_one.py::probe_match_moved_unit_two_to_one
# hd: match_moved_unit
def match_moved_unit(earlier, later, earlier_units, later_units):
    counts = [[unit["sha256"] for unit in units] for units in (earlier_units, later_units)]
    groups = {}
    for side, entries in enumerate((earlier, later)):
        for entry in filter(lambda item: item["identity"]["span"] is not None and all(digests.count(item["identity"]["unit_sha256"]) == 1 for digests in counts), entries):
            identity = entry["identity"]
            key = json.dumps([identity[name] for name in ("unit_sha256", "change_kind", "span", "original_sha256", "replacement_sha256")], sort_keys=True)
            groups.setdefault(key, ([], []))[side].append(entry)
    single = filter(lambda group: len(group[0]) == 1 and len(group[1]) == 1 and group[0][0]["identity"]["unit"] != group[1][0]["identity"]["unit"], groups.values())
    return [{"earlier": old["identity"], "later": new, "rule": "moved_unit"} for (old,), (new,) in single]


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::match_moved_definition -> feature=specs/features/honest-mutation.feature::match_moved_definition pairs nothing for an ambiguous or changed definition -> test=python/honest-mutation/conformance/probe_match_moved_definition_ambiguous_or_changed.py::probe_match_moved_definition_ambiguous_or_changed
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::match_moved_definition -> feature=specs/features/honest-mutation.feature::match_moved_definition relocates an entry whose definition bytes are unchanged -> test=python/honest-mutation/conformance/probe_match_moved_definition_relocates.py::probe_match_moved_definition_relocates
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::match_moved_definition -> feature=specs/features/honest-mutation.feature::match_moved_definition leaves two earlier entries that fit one later entry unpaired -> test=python/honest-mutation/conformance/probe_match_moved_definition_two_to_one.py::probe_match_moved_definition_two_to_one
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::match_moved_definition -> feature=specs/features/honest-mutation.feature::match_moved_definition pairs nothing when any unit has NOTHING definitions -> test=python/honest-mutation/conformance/probe_match_moved_definition_unknown_definitions.py::probe_match_moved_definition_unknown_definitions
# hd: match_moved_definition
def match_moved_definition(earlier, later, earlier_units, later_units):
    match all(unit["definitions"] is not None for unit in earlier_units + later_units):
        case False:
            return []
    counts = [[definition["sha256"] for unit in units for definition in unit["definitions"]] for units in (earlier_units, later_units)]
    groups = {}
    for side, entries in enumerate((earlier, later)):
        for entry in filter(lambda item: item["identity"]["span"] is not None and item["anchor"] is not None and all(digests.count(item["anchor"]["definition_sha256"]) == 1 for digests in counts), entries):
            identity = entry["identity"]
            key = json.dumps([entry["anchor"], identity["change_kind"], identity["original_sha256"], identity["replacement_sha256"]], sort_keys=True)
            groups.setdefault(key, ([], []))[side].append(entry)
    single = filter(lambda group: len(group[0]) == 1 and len(group[1]) == 1, groups.values())
    return [{"earlier": old["identity"], "later": new, "rule": "moved_definition"} for (old,), (new,) in single]


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::encode_comparison -> feature=specs/features/honest-mutation.feature::encode_comparison uses the report encoding -> test=python/honest-mutation/conformance/probe_encode_comparison_encoding.py::probe_encode_comparison_encoding
# hd: encode_comparison
def encode_comparison(comparison):
    return (json.dumps(comparison, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False) + "\n").encode("utf-8")


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::comparison_status -> feature=specs/features/honest-mutation.feature::comparison_status maps each answer and a failed write -> test=python/honest-mutation/conformance/probe_comparison_status_mapping.py::probe_comparison_status_mapping
# hd: comparison_status
def comparison_status(comparison, result):
    match result["written"]:
        case True:
            return {"held": 0, "revived": 10, "unproven": 11, "not_comparable": 12}[comparison["answer"]]
        case _:
            return 3


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_report -> feature=specs/features/honest-mutation.feature::write_report answers write_failed for an operating system error or an absent path -> test=python/honest-mutation/conformance/probe_write_report_failed.py::probe_write_report_failed
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_report -> feature=specs/features/honest-mutation.feature::write_report leaves an existing target readable and writable by its owner only -> test=python/honest-mutation/conformance/probe_write_report_owner_only.py::probe_write_report_owner_only
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_report -> feature=specs/features/honest-mutation.feature::write_report replaces the target with the whole content -> test=python/honest-mutation/conformance/probe_write_report_replaces.py::probe_write_report_replaces
# hd: write_report
def write_report(path, content):
    failed = {"written": False, "fault": {"problem": "write_failed", "remedy": "name a report path in a writable directory with free space"}}
    match path:
        case None:
            return failed
    try:
        handle = tempfile.NamedTemporaryFile(dir=os.path.dirname(os.path.abspath(path)), delete=False)
        try:
            with handle:
                os.chmod(handle.name, 0o600)  # the umask can narrow the mode the file was created with
                handle.write(content)
                handle.flush()
            os.replace(handle.name, path)
        finally:
            match os.path.lexists(handle.name):
                case True:
                    os.unlink(handle.name)
    except OSError:
        return failed
    return {"written": True, "fault": None}


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_comparison -> feature=specs/features/honest-mutation.feature::write_comparison answers write_failed when stdout cannot be written -> test=python/honest-mutation/conformance/probe_write_comparison_closed_pipe.py::probe_write_comparison_closed_pipe
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_comparison -> feature=specs/features/honest-mutation.feature::write_comparison writes and flushes the bytes to stdout -> test=python/honest-mutation/conformance/probe_write_comparison_writes_and_flushes.py::probe_write_comparison_writes_and_flushes
# hd: write_comparison
def write_comparison(content):
    # The descriptor is written directly so that a closed pipe leaves nothing buffered to fail again at exit.
    try:
        sys.stdout.flush()
        remaining = memoryview(content)
        while remaining:
            remaining = remaining[os.write(sys.stdout.fileno(), remaining):]
    except OSError:
        return {"written": False, "fault": {"problem": "write_failed", "remedy": "send the comparison to a writable stream"}}
    return {"written": True, "fault": None}


# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_notice -> feature=specs/features/honest-mutation.feature::write_notice answers write_failed when stderr cannot be written -> test=python/honest-mutation/conformance/probe_write_notice_closed_stderr.py::probe_write_notice_closed_stderr
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_notice -> feature=specs/features/honest-mutation.feature::write_notice prints one line for a fault and nothing for NOTHING -> test=python/honest-mutation/conformance/probe_write_notice_line.py::probe_write_notice_line
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_notice -> feature=specs/features/honest-mutation.feature::write_notice answers write_failed for an absent stderr -> test=python/honest-mutation/conformance/probe_write_notice_absent_stderr.py::probe_write_notice_absent_stderr
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_notice -> feature=specs/features/honest-mutation.feature::write_notice answers write_failed for a closed stderr object -> test=python/honest-mutation/conformance/probe_write_notice_closed_object.py::probe_write_notice_closed_object
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_notice -> feature=specs/features/honest-mutation.feature::write_notice answers write_failed when the flush fails -> test=python/honest-mutation/conformance/probe_write_notice_flush_fails.py::probe_write_notice_flush_fails
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_notice -> feature=specs/features/honest-mutation.feature::write_notice writes through a stderr object that has no descriptor -> test=python/honest-mutation/conformance/probe_write_notice_no_descriptor.py::probe_write_notice_no_descriptor
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_notice -> feature=specs/features/honest-mutation.feature::write_notice encodes the line as UTF-8 with backslashreplace whatever stderr uses -> test=python/honest-mutation/conformance/probe_write_notice_utf8_backslashreplace.py::probe_write_notice_utf8_backslashreplace
# hd: write_notice
def write_notice(fault):
    match fault:
        case {"problem": problem, "remedy": remedy}:
            failed = {"written": False, "fault": {"problem": "write_failed", "remedy": "send the notice to a writable stream"}}
            match sys.stderr is None or sys.stderr.closed:
                case True:
                    return failed
            line = f"mutate: report not written: {problem}: {remedy}\n".encode("utf-8", "backslashreplace")
            try:
                sys.stderr.flush()
                try:
                    descriptor = sys.stderr.fileno()
                except io.UnsupportedOperation:
                    sys.stderr.write(line.decode("utf-8"))
                    sys.stderr.flush()
                else:
                    # The descriptor is written directly so that a closed pipe leaves nothing buffered to fail again at exit.
                    remaining = memoryview(line)
                    while remaining:
                        remaining = remaining[os.write(descriptor, remaining):]
            except OSError:
                return failed
    return {"written": True, "fault": None}


match __name__:
    case "__main__":
        sys.exit(main(sys.argv[1:]))
