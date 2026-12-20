"""The orchestrators and doors (§2.1, §2.3). check_paths and run_check compose the
pure core over the discovered files; startup_check and main are the doors that turn
the result into a stderr print, a process exit or a raised HonestCheckError. The
doors hold no checking logic — they carry I/O only."""

from pathlib import Path, PureWindowsPath

from ._util import choose, pick, read_or
from .boundary import (
    discover_declaration,
    resolve_declaration,
    _read_role_paths,
    _role_identity,
    _read_files,
    _eligible_files,
    load_config,
    _find_config,
    _read_settings,
    _config_result,
    pair_source,
    read_declaration,
    read_fault,
    read_format_manifest,
    read_source,
    _inventory_paths,
    _inventory_plan,
    _inventory_file,
    _inventory_result,
    resolve_command_config,
    resolve_rule_config,
    write_cli_error,
    write_report,
    write_startup_error,
)
from .context import advance_parse, assemble_context, grammar_for_path, read_parsed_tree
from .crossing import (
    _exported_names,
    _role_entries,
    _route_intake_vocabularies,
    check_parsed_auth,
    check_parsed_references,
    check_parsed_roles,
    cross_parsed_declaration,
    empty_rule_config,
    export_inputs,
    normalize_exports,
)
from .errors import HonestCheckError
from .report import (
    blocking_findings,
    format_github,
    format_human,
    format_json,
    format_junit,
    parse_args,
    prepare_report,
    resolve_exit_code,
    severity_rank,
)
from .rules import check_chain_intake, check_source
from .seams import check_seams

_CODE_SUFFIXES = (".py", ".js", ".mjs", ".cjs", ".rb", ".go")
_PREVIEW_RULES = {"HC-P018"}

_BY_FORMAT = {
    "human": format_human,
    "json": format_json,
    "github": format_github,
    "junit": format_junit,
}


# ---- the startup path (§2.3) ------------------------------------------------


# inherits: hd=python/honest-check/honest-check.hd::startup_terminal_policy -> feature=specs/features/honest-check.feature::startup_terminal_policy prepares each action for an unknown grammar -> test=python/honest-check/conformance/probe_startup_parse_disposition.py::probe_startup_parse_disposition
# hd: startup_terminal_policy
def startup_terminal_policy(result, on_error):
    plan = {"value": None, "stderr_lines": [], "exceptions": []}
    match on_error, result:
        case None, _:
            plan["value"] = result
        case _, {"err": {"message": message}}:
            match on_error:
                case "warn":
                    plan["value"] = result
                    plan["stderr_lines"].append(message)
                case "raise":
                    exception = HonestCheckError(message)
                    exception.parse_failure = result
                    plan["exceptions"].append(exception)
                case "halt":
                    plan["stderr_lines"].append(message)
                    plan["exceptions"].append(SystemExit(1))
        case _:
            findings = result["all"]
            blocking = result["blocking"]
            match on_error, bool(blocking):
                case "raise", False:
                    plan["value"] = findings
                    return plan
                case "raise", True:
                    report = findings
                case _:
                    report = blocking
            rendered = "\n".join(
                "{source_location}: {severity} {rule_id}: {message}".format_map(finding)
                for finding in report
            )
            match on_error, bool(blocking):
                case "raise", _:
                    plan["exceptions"].append(HonestCheckError(rendered))
                case "halt", True:
                    plan["stderr_lines"].append(rendered)
                    plan["exceptions"].append(SystemExit(1))
                case _:
                    plan["value"] = findings
                    plan["stderr_lines"].append(rendered)
    return plan


# inherits: hd=python/honest-check/honest-check.hd::_run_startup -> feature=specs/features/honest-check.feature::_run_startup completes after ordered intact and recovered input -> test=python/honest-check/conformance/probe_run_startup_plan.py::probe_run_startup_plan
# hd: _run_startup
def _run_startup(paths, severity, on_error):
    rule_config = resolve_rule_config(load_config())
    findings = []
    for path in paths:
        source = read_source(path)
        grammar = grammar_for_path(path)
        match grammar:
            case {"err": _}:
                parsed = grammar
            case _:
                parsed = read_parsed_tree(source, grammar)
        progress = advance_parse(parsed, source, path, rule_config)
        result = progress["value"]
        match progress["ready"]:
            case []:
                break
            case ready:
                for context in ready:
                    findings.extend(check_source(context, None, startup=True))
    else:
        result = {
            "all": findings,
            "blocking": blocking_findings(findings, severity_rank(severity)),
        }

    plan = startup_terminal_policy(result, on_error)
    for text in plan["stderr_lines"]:
        write_startup_error(text)
    return plan


# inherits: hd=python/honest-check/honest-check.hd::check_paths -> feature=specs/features/honest-check.feature::check_paths -> test=python/honest-check/conformance/probe_check_paths.py::probe_check_paths
# hd: check_paths
def check_paths(paths, severity):
    return _run_startup(paths, severity, None)["value"]


# inherits: hd=python/honest-check/honest-check.hd::startup_check -> feature=specs/features/honest-check.feature::startup_check -> test=python/honest-check/conformance/probe_startup_check.py::probe_startup_check
# hd: startup_check
def startup_check(paths, on_error, severity):
    plan = _run_startup(paths, severity, on_error)
    for exception in plan["exceptions"]:
        raise exception
    return plan["value"]


# ---- the CLI path (§2.1) ----------------------------------------------------


# inherits: hd=python/honest-check/honest-check-command.hd::file_check -> feature=specs/features/honest-check.feature::file_check -> test=python/honest-check/conformance/probe_file_check.py::probe_file_check
# hd: file_check
def file_check(context, declaration):
    return {"context": context, "declaration": declaration}


# inherits: hd=python/honest-check/honest-check-command.hd::_check_each_file -> feature=specs/features/honest-check.feature::_check_each_file resolves sibling ownership from exact source definition and card -> test=python/honest-check/conformance/probe_check_each_file_split_roles.py::probe_check_each_file_split_roles
# inherits: hd=python/honest-check/honest-check-command.hd::_check_each_file -> feature=specs/features/honest-check.feature::_check_each_file rejects ownership rows with noncanonical package-relative paths -> test=python/honest-check/conformance/probe_check_each_file_noncanonical_ownership.py::probe_check_each_file_noncanonical_ownership
# hd: _check_each_file
def _check_each_file(files):
    out = []
    for item in files:
        context = item["context"]
        evidence = item["declaration"]
        match evidence:
            case {"primary": primary, "metadata": _}:
                match context["path"].endswith(".py"):
                    case True:
                        cards = pick(
                            "role_cards" in context, lambda: context["role_cards"],
                            lambda: _file_role_cards(context, evidence),
                        )
                        evidence = {offset: card["role"] for offset, (_, card) in cards.items()}
                    case _:
                        evidence = primary
        out.extend(check_source(context, evidence))
    return out


# inherits: hd=python/honest-check/honest-check-command.hd::_file_role_cards -> feature=specs/features/honest-check.feature::_file_role_cards preserves sibling and base root attribution -> test=python/honest-check/conformance/probe_file_role_cards.py::probe_file_role_cards
# hd: _file_role_cards
def _file_role_cards(context, evidence):
    match evidence:
        case {"source_path": source_path, "primary": primary, "siblings": siblings, "metadata": metadata}:
            pass
        case _:
            source_path, primary, siblings, metadata = context["path"], evidence, {}, {}

    claims = {}
    owner_uses = {}
    match metadata:
        case {"tool": {"honest-check": {"role-owners": list() as rows}}}:
            for row in rows:
                # Count identifiable claims even when the rest of the row is invalid.
                match row:
                    case {"source": str() as source, "definition": str() as name}:
                        claims.setdefault((source, name), []).append(row)
                match row:
                    case {"owner": str() as owner}:
                        owner_uses.setdefault(owner, []).append(row)

    definitions = {}
    for entry in _role_entries([context]):
        definitions.setdefault(entry["name"], []).append(entry["fdef"])

    cards = {}
    for name, candidates in definitions.items():
        match candidates:
            case [node]:
                match node.has_error or node.is_missing:
                    case True:
                        continue
            case _:
                continue
        match claims.get((source_path, name)):
            case None:
                declaration = primary
            case [{"source": source, "definition": _, "owner": str() as owner, **extra}]:
                basename, separator, card_name = owner.partition("::")
                canonical_source = (
                    source.endswith(".py") and "\\" not in source
                    and all(part not in ("", ".", "..") for part in source.split("/"))
                    and not PureWindowsPath(source).drive
                )
                valid_claim = (
                    not extra and canonical_source and bool(separator)
                    and card_name == name and len(owner_uses[owner]) == 1
                )
                match valid_claim:
                    case False:
                        continue
                declaration = siblings.get(basename)
            case _:
                continue
        match declaration:
            case {"name": owner_name, "functions": declared}:
                matching = list(filter(lambda card: card["name"] == name, declared))
                match matching:
                    case [card]:
                        cards[node.start_byte] = (owner_name, card)
    return cards



# inherits: hd=python/honest-check/honest-check-command.hd::_whole_program -> feature=specs/features/honest-check.feature::_whole_program -> test=python/honest-check/conformance/probe__whole_program.py::probe__whole_program
# hd: _whole_program
def _persist_writers(seam_evidence):
    match seam_evidence:
        case {"declarations": {"honest-persist": {"functions": functions}}}:
            return tuple(
                function["name"]
                for function in filter(lambda item: any(
                    effect["direction"] == "writes" and effect["target"].split(":", 1)[0] == "database"
                    for effect in read_or(item, "side_effects", [])
                ), functions)
            )
        case _:
            return ()


def _whole_program(sources, contexts, format_vocabulary, seam_evidence=None):
    code = list(filter(lambda ctx: ctx["path"].endswith(_CODE_SUFFIXES), contexts))
    return (
        check_parsed_references(sources, code, format_vocabulary)
        + check_parsed_roles(code, None)
        + check_parsed_auth(code)
        + check_chain_intake(code, _route_intake_vocabularies(code, contexts))
        + pick(seam_evidence is None, lambda: [], lambda: check_seams(**seam_evidence))
    )


# inherits: hd=python/honest-check/honest-check-command.hd::cli_parse_disposition -> feature=specs/features/honest-check.feature::cli_parse_disposition preserves the parser message and failure -> test=python/honest-check/conformance/probe_cli_parse_disposition.py::probe_cli_parse_disposition
# hd: cli_parse_disposition
def cli_parse_disposition(parse_failure):
    return {
        "message": parse_failure["err"]["message"],
        "parse_failure": parse_failure,
    }


# inherits: hd=python/honest-check/honest-check-command.hd::cli_terminal_policy -> feature=specs/features/honest-check.feature::cli_terminal_policy prepares completed codes for each recipient -> test=python/honest-check/conformance/probe_cli_terminal_policy.py::probe_cli_terminal_policy
# inherits: hd=python/honest-check/honest-check-command.hd::cli_terminal_policy -> feature=specs/features/honest-check.feature::cli_terminal_policy prepares a declaration admission fault for each recipient -> test=python/honest-check/conformance/probe_cli_terminal_policy.py::probe_cli_terminal_policy
# inherits: hd=python/honest-check/honest-check-command.hd::cli_terminal_policy -> feature=specs/features/honest-check.feature::cli_terminal_policy prepares the original no-tree failure for each recipient -> test=python/honest-check/conformance/probe_cli_terminal_policy.py::probe_cli_terminal_policy
# hd: cli_terminal_policy
def cli_terminal_policy(result, recipient):
    plan = {"value": None, "stderr_lines": [], "exceptions": []}
    match result:
        case str() as code:
            plan["value"] = pick(recipient == "shell", lambda: int(code), lambda: code)
            return plan
        case {"err": _}:
            direct = cli_parse_disposition(result)
            message = direct["message"]
        case _:
            direct = result
            message = f"{result['problem']} — {result['remedy']}"

    match recipient:
        case "direct":
            plan["value"] = direct
        case "python":
            exception = HonestCheckError(message)
            match direct:
                case {"parse_failure": failure}:
                    exception.parse_failure = failure
            plan["exceptions"].append(exception)
        case _:
            plan["stderr_lines"].append(message)
            plan["exceptions"].append(SystemExit(2))
    return plan


def _discovery_fault(path, reason):
    """The Fault for a file whose declaration could not be chosen (§3.6). It travels
    by return to the door, like the failed --declaration read (§HC-R002)."""
    return {
        "problem": f"declaration discovery for {path}: {reason}",
        "remedy": "give the file exactly one owning declaration (one Ownership line naming it) and make that declaration parse",
    }


# inherits: hd=python/honest-check/honest-check-command.hd::_run_command -> feature=specs/features/honest-check.feature::_run_command writes the ordinary report and returns the completed recipient plan -> test=python/honest-check/conformance/probe_run_command_plan.py::probe_run_command_plan
# inherits: hd=python/honest-check/honest-check-command.hd::_run_command -> feature=specs/features/honest-check.feature::_run_command executes the prepared stderr write for failed declaration admission -> test=python/honest-check/conformance/probe_run_command_plan.py::probe_run_command_plan
# inherits: hd=python/honest-check/honest-check-command.hd::_run_command -> feature=specs/features/honest-check.feature::_run_command skips the separate export input when HC-REF005 is excluded -> test=python/honest-check/conformance/probe_run_command_export_exclusion.py::probe_run_command_export_exclusion
# inherits: hd=python/honest-check/honest-check-command.hd::_run_command -> feature=specs/features/honest-check.feature::_run_command verifies a direct exception from a separate initializer -> test=python/honest-check/conformance/probe_run_command_separate_initializer.py::probe_run_command_separate_initializer
# hd: _run_command
def _run_command(argv, recipient):
    args = parse_args(argv)
    config_path = pick(bool(args["config_path"]), lambda: Path(args["config_path"]), _find_config)
    command = resolve_command_config(args, _config_result(config_path, _read_settings(config_path)))
    match command:
        case {"problem": _}:
            plan = cli_terminal_policy(command, recipient)
            for message in plan["stderr_lines"]:
                write_cli_error(message)
            return plan
    args, project = command["args"], command["project"]
    files = iter(_eligible_files(_read_files(args["paths"]), project["exclude"]))
    declaration = pick(args["declaration"], lambda: read_declaration(args["declaration"]), lambda: None)
    match declaration:
        case str() as reason:
            result, agenda = read_fault(reason), []
        case _:
            agenda, rule_config = ["ordinary"], pick(declaration is None, lambda: command["rule_config"], empty_rule_config)

    sources = []
    contexts = []
    original = None
    normalized = None
    invalid_list_location = None
    export_path = args["exports"]
    rule_ids = args["include_rules"]
    export_selected = (not rule_ids or "HC-REF005" in rule_ids) and "HC-REF005" not in args["exclude_rules"]

    while agenda:
        stage = agenda.pop()
        match stage:
            case "ordinary":
                path = next(files, None)
                match path is None:
                    case True:
                        agenda = ["complete"]
                        match declaration is not None and bool(export_path) and export_selected:
                            case True:
                                agenda = ["normalized exports"]
                        continue
                source = read_source(path)
                grammar = grammar_for_path(path)
                reused = None
            case "normalized exports":
                export_file = Path(export_path).absolute()
                existing = next(filter(lambda ctx: Path(ctx["path"]).absolute() == export_file, contexts), None)
                export_source = pick(existing is None, lambda: read_source(export_path), lambda: existing["source"])
                match export_source:
                    case b"":
                        agenda = ["complete"]
                        continue
                path = "exports.py"
                source = normalize_exports(export_source)
                export_grammar = grammar_for_path(path)
                grammar = export_grammar
                python_context = pick(
                    existing is not None and grammar_for_path(existing["path"]) == grammar,
                    lambda: existing,
                    lambda: None,
                )
                reused = pick(
                    python_context is not None and source == export_source,
                    lambda: python_context["root"],
                    lambda: None,
                )
            case "original exports":
                path = export_path
                source = export_source
                grammar = export_grammar
                reused = None
            case _:
                match {"complete": declaration}[stage]:
                    case None:
                        chosen = [resolve_declaration(ctx["path"]) for ctx in contexts]
                        faulted = list(filter(lambda row: row[1]["fault"] is not None, zip(contexts, chosen)))
                        match faulted:
                            case [(first_context, first_choice), *_]:
                                result = _discovery_fault(first_context["path"], first_choice["fault"])
                                break
                        prepared = [
                            file_check({
                                **ctx,
                                "role_source": _role_identity(*_read_role_paths(ctx["path"])),
                                "role_cards": _file_role_cards(ctx, choice["declaration"]),
                            }, choice["declaration"])
                            for ctx, choice in zip(contexts, chosen)
                        ]
                        manifest_path = project["format_manifest"]
                        manifest = pick(bool(manifest_path), lambda: read_format_manifest(manifest_path), lambda: None)
                        seam_rules = {"HC-REF006", "HC-REF007", "HC-REF008", "HC-REF012", "HC-ST001"}
                        selected = set(rule_ids) or seam_rules
                        seam_evidence = None
                        match bool(seam_rules & (selected - set(args["exclude_rules"]))):
                            case True:
                                code_paths = [ctx["path"] for ctx in filter(lambda ctx: ctx["path"].endswith(_CODE_SUFFIXES), contexts)]
                                inventory = _inventory_plan(_inventory_paths(code_paths))
                                seam_evidence = _inventory_result(inventory, map(_inventory_file, inventory["files"]))
                        match seam_evidence:
                            case {"problem": _, "remedy": _}:
                                result = seam_evidence
                                break
                        writers = _persist_writers(seam_evidence)
                        diagnostics = _check_each_file([
                            {**item, "context": {**item["context"], "persist_writers": writers}}
                            for item in prepared
                        ]) + _whole_program(
                            sources, [item["context"] for item in prepared], manifest, seam_evidence
                        )
                    case _:
                        initializer = export_inputs(original, normalized, invalid_list_location)
                        diagnostics = cross_parsed_declaration(contexts, declaration, initializer, rule_ids)
                visible_preview = choose(args["report_mode"], _PREVIEW_RULES, set(rule_ids))
                hidden = _PREVIEW_RULES - visible_preview
                diagnostics = list(filter(lambda finding: finding["rule_id"] not in hidden, diagnostics))
                report = prepare_report(diagnostics, args, project["adoption"])
                write_report(read_or(_BY_FORMAT, args["format"], format_human)(report))
                result = resolve_exit_code(report)
                break

        match reused:
            case None:
                parsed = read_parsed_tree(source, grammar)
                progress = advance_parse(parsed, source, path, rule_config)
                result = progress["value"]
                ready = progress["ready"]
            case _:
                ready = (assemble_context(reused, source, path, rule_config),)

        for context in ready:
            match stage:
                case "ordinary":
                    sources.append(pair_source(path, source))
                    contexts.append(context)
                    agenda = ["ordinary"]
                case "normalized exports":
                    normalized = context
                    agenda = ["complete"]
                    advertised = _exported_names(normalized)
                    match advertised is None, bool(advertised):
                        case True, _:
                            invalid_list_location = export_path
                        case False, True:
                            match python_context, export_source == source:
                                case None, False:
                                    agenda = ["original exports"]
                                case None, True:
                                    original = assemble_context(context["root"], export_source, export_path, rule_config)
                                case _:
                                    original = python_context
                case _:
                    original = {"original exports": context}[stage]
                    agenda = ["complete"]

    plan = cli_terminal_policy(result, recipient)
    for message in plan["stderr_lines"]:
        write_cli_error(message)
    return plan


# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check runs in base mode -> test=python/honest-check/conformance/probe_run_check_mixed_inputs.py::probe_run_check_mixed_inputs
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check reports a recovered syntax error in base mode -> test=python/honest-check/conformance/probe_run_check_recovered.py::probe_run_check_recovered
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check applies declared split roles only to their owned Python definitions in base mode -> test=python/honest-check/conformance/probe_run_check_split_roles.py::probe_run_check_split_roles
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check completes configured declaration crossing -> test=python/honest-check/conformance/probe_run_check_configured_crossing.py::probe_run_check_configured_crossing
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check returns a fault when the configured declaration cannot be read -> test=python/honest-check/conformance/probe_run_check_configured_declaration_unreadable.py::probe_run_check_configured_declaration_unreadable
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check admits only one conventional seam inventory -> test=python/honest-check/conformance/probe_cli_seam_inventory.py::probe_cli_seam_inventory
# hd: run_check
def run_check(argv):
    return _run_command(argv, "direct")["value"]


# inherits: hd=python/honest-check/honest-check-command.hd::main -> feature=specs/features/honest-check.feature::main -> test=python/honest-check/conformance/probe_main.py::probe_main
# inherits: hd=python/honest-check/honest-check-command.hd::main -> feature=specs/features/honest-check.feature::main returns zero when report mode completes with errors -> test=python/honest-check/conformance/probe_cli_report_findings.py::probe_cli_report_findings
# hd: main
def main(argv):
    plan = _run_command(argv, "python")
    for exception in plan["exceptions"]:
        raise exception
    return plan["value"]
