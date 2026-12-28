"""The world-facing layer: the readers that pull source, config, templates and live
modules; the two doors (the CLI run and the pytest collection hook); the orchestrators
that drive the pure core; and the four sinks (spec sections 3.6, 4.8, 8.5, 9.5, 11).
I/O lives only here, at the declared readers, doors and sinks; the orchestrators compose
the pure core and touch the world only through them.
"""

import builtins
import copy
import importlib
import inspect
import io
import json
import math
import os
import selectors
import signal
import subprocess
import sys
import time
import tomllib
from collections.abc import Mapping
from itertools import combinations
from pathlib import Path

from honest_auth import NOTHING, registered_provider, validate_provider
from honest_parse import parse_root_node, walk
from honest_type import fault as type_fault, is_fault
from honest_type.chains import chain_meta, is_chain, is_link, link_meta
from honest_type.state_machine import transition

from honest_test._gate_honesty import _finding
from honest_test._util import _choose, _pick, _read_or
from honest_test.analyze import _convert_numbers, _numeric_steps, classify_mutant_result, parse_source, resolve_supplied_config, source_mutants
from honest_test.generate import adversarial_neighbors, enumerate_sets, enumerate_test_cases, generate_scaffolding
from honest_test.honesty import (
    body_findings,
    chain_contract_findings,
    invoke_probe,
    monitor_findings,
    mutation_findings,
    purity_findings,
    run_idempotency_check,
    run_auth_honesty_check,
    read_monitored_link,
    server_rejection,
)
from honest_test.machines import test_adversarial_state_machine, test_invalid_transitions, test_valid_transitions
from honest_test.mutation_spans import apply_verified_mutation, build_mutation_span_index, plan_mutation_run
from honest_test.predicate_analysis import classify_predicate, enumerate_lengths, fibonacci_sequence, supplied_cases
from honest_test.persist_components import run_startup_isolation_check, test_css_isolation, test_route_isolation
from honest_test.quality import _quality_findings, _quality_limits
from honest_test.report import (
    build_coverage_report,
    build_run_report,
    coverage_ratio,
    render_report,
)

NONDETERMINISTIC_CALLS = (
    "time.time", "time.time_ns", "time.monotonic", "time.perf_counter", "time.process_time", "time.sleep",
    "random.random", "random.randint", "random.getrandbits", "random.choice", "random.randrange",
    "secrets.choice", "secrets.randbelow", "secrets.randbits", "secrets.token_bytes", "secrets.token_hex", "secrets.token_urlsafe",
    "uuid.uuid1", "uuid.uuid3", "uuid.uuid4", "uuid.uuid5", "os.urandom",
    "os.getenv", "os.getlogin", "os.getpid", "os.getppid", "os.getcwd", "os.uname", "os.environ.get", "getpass.getuser",
    "platform.machine", "platform.node", "platform.release", "platform.system", "platform.version", "platform.python_version",
    "threading.current_thread", "threading.get_ident", "threading.active_count",
    "multiprocessing.current_process", "multiprocessing.cpu_count",
    "asyncio.get_event_loop", "asyncio.current_task",
    "id",
)


# ---- readers ---------------------------------------------------------------


# inherits: hd=python/honest-test/honest-test.hd::read_source -> feature=specs/features/honest-test.feature::read_source pulls one source file's text from disk -> test=python/honest-test/conformance/probe_read_source.py::probe_read_source
# hd: read_source
def read_source(path):
    """Pull one source file's complete text from disk (section 11)."""
    return Path(path).read_text(encoding="utf-8")


# inherits: hd=python/honest-test/honest-test.hd::read_config -> feature=specs/features/honest-test.feature::read_config reads honest-test.toml and decodes it to a plain table -> test=python/honest-test/conformance/probe_read_config.py::probe_read_config
# hd: read_config
def read_config(path):
    """Read honest-test.toml once and decode it to the plain parsed table; the empty table
    when the file does not exist (sections 3.6, 10)."""
    source = Path(path)
    return _pick(source.exists(), lambda: tomllib.loads(source.read_text(encoding="utf-8")), lambda: {})


# inherits: hd=python/honest-test/honest-test.hd::read_template -> feature=specs/features/honest-test.feature::read_template reads one shipped step-library template file -> test=python/honest-test/conformance/probe_read_template.py::probe_read_template
# hd: read_template
def read_template(path):
    """Read one shipped step-library template file's complete text (sections 8.2, 8.4,
    8.6)."""
    return Path(path).read_text(encoding="utf-8")


# inherits: hd=python/honest-test/honest-test.hd::load_under_test -> feature=specs/features/honest-test.feature::load_under_test reloads identical stems from the selected source directory -> test=python/honest-test/conformance/probe_load_under_test_distinct_directories.py::probe_load_under_test_distinct_directories
# inherits: hd=python/honest-test/honest-test.hd::load_under_test -> feature=specs/features/honest-test.feature::load_under_test restores process import state after a failed import -> test=python/honest-test/conformance/probe_load_under_test_failed_import.py::probe_load_under_test_failed_import
# hd: load_under_test
def load_under_test(src_dir):
    """Import each module under src/ and read its live declarations (section 11): the
    vocabularies, bindings, links, link declarations, chains, machines, schemas, components,
    providers and gates. Loading runs each module's own top-level code, so this is a
    boundary."""
    stems = _module_stems(_module_files(src_dir))
    modules = _import_modules(src_dir, stems)
    return _read_declarations(_module_inventory(src_dir, modules))


# inherits: hd=python/honest-test/honest-test.hd::_module_files -> feature=python/honest-test/features/honest-test.feature::_module_files lists Python sources -> test=python/honest-test/conformance/probe_load_under_test.py::probe_load_under_test
# hd: _module_files
def _module_files(src_dir):
    return Path(src_dir).glob("*.py")


# inherits: hd=python/honest-test/honest-test.hd::_module_stems -> feature=python/honest-test/features/honest-test.feature::_module_stems orders imports by path -> test=python/honest-test/conformance/probe_load_under_test.py::probe_load_under_test
# hd: _module_stems
def _module_stems(paths):
    return [path.stem for path in sorted(paths)]


# inherits: hd=python/honest-test/honest-test.hd::_import_modules -> feature=python/honest-test/features/honest-test.feature::_import_modules restores the import environment -> test=python/honest-test/conformance/probe_load_under_test_failed_import.py::probe_load_under_test_failed_import
# hd: _import_modules
def _import_modules(src_dir, stems):
    cached_modules = dict()
    for stem in filter(sys.modules.__contains__, stems):
        cached_modules[stem] = sys.modules[stem]
    original_path = sys.path
    original_entries = list(original_path)
    try:
        for stem in stems:
            sys.modules.pop(stem, None)
        original_path.insert(0, str(src_dir))
        return list(map(importlib.import_module, stems))
    finally:
        for stem in stems:
            sys.modules.pop(stem, None)
        sys.modules.update(cached_modules)
        original_path[:] = original_entries
        sys.path = original_path



# inherits: hd=python/honest-test/honest-test.hd::_read_declarations -> feature=python/honest-test/features/honest-test.feature::_read_declarations reads available adjacent declarations -> test=python/honest-test/conformance/probe_load_under_test.py::probe_load_under_test
# hd: _read_declarations
def _read_declarations(steps):
    source = None
    while (request := steps.send(source))[0] is not None:
        path = request[0]
        source = None
        match path.is_file():
            case True:
                source = path.read_text(encoding="utf-8")
    return request[1]


# inherits: hd=python/honest-test/honest-test.hd::_module_inventory -> feature=python/honest-test/features/honest-test.feature::_module_inventory combines live metadata with exposed components -> test=python/honest-test/conformance/probe_load_under_test.py::probe_load_under_test
# hd: _module_inventory
def _module_inventory(src_dir, modules):
    attributes = [value for module in modules for value in vars(module).values()]
    registries = filter(lambda value: isinstance(value, Mapping) and set(value) == {"provider"}, attributes)
    providers = []
    for provider in map(registered_provider, registries):
        match provider is not NOTHING and not is_fault(validate_provider(provider)):
            case True:
                match any(map(lambda known: known is provider, providers)):
                    case False:
                        providers.append(provider)
    declared_components = []
    for module in modules:
        declaration = Path(src_dir) / f"{module.__name__}.hd"
        source = yield declaration, None
        match source:
            case str():
                root = parse_root_node(source.encode("utf-8"), "hd")
                exposes = filter(lambda node: node.type == "expose_decl", walk(root))
                for node in exposes:
                    match node.child_by_field_name("kind").text:
                        case b"component":
                            name = node.child_by_field_name("name").text.decode("utf-8")
                            declared_components.append(vars(module)[name])
    marked_components = filter(
        lambda value: isinstance(value, Mapping) and bool(value.get("__honest_component__")),
        attributes,
    )
    components = []
    for component in (*declared_components, *marked_components):
        match any(map(lambda known: known is component, components)):
            case False:
                components.append(component)
    links = list(filter(is_link, attributes))
    vocabularies = list(filter(lambda value: hasattr(value, "get") and "base_types" in value, attributes))
    machines = list(filter(lambda value: hasattr(value, "get") and "transitions" in value and "states" in value, attributes))
    named_chains = [
        (module.__name__, name, value) for module in modules
        for name, value in filter(lambda item: is_chain(item[1]), vars(module).items())
    ]
    chains = [value for _, _, value in named_chains]

    # inherits: hd=python/honest-test/honest-test.hd::_contract -> feature=specs/features/honest-test.feature::_contract builds a link contract row from the declared chain metadata -> test=python/honest-test/conformance/probe_load_under_test.py::probe_load_under_test
    # hd: _contract
    def _contract(module, name, chain):
        chain_links = chain_meta(chain)["links"]
        pending = list(reversed(chain_links))
        flattened = []
        while pending:
            link = pending.pop()
            match is_chain(link):
                case True:
                    pending.extend(reversed(chain_meta(link)["links"]))
                case _:
                    flattened.append(link)
        upstream = link_meta(next(iter(flattened), None))
        return {
            "name": name, "module": module, "links": chain_links,
            "vocab": _read_or(upstream, "accepts", None),
            "binding": _read_or(upstream, "binds", None) or {},
            "boundary": any(map(lambda link: _read_or(link_meta(link), "boundary", False), flattened)),
        }

    yield None, {
        "vocabularies": vocabularies,
        "bindings": [],
        "links": links,
        "link_declarations": [link_meta(link) for link in links],
        "chains": chains,
        "chain_declarations": [_contract(module, name, chain) for module, name, chain in named_chains],
        "machines": machines,
        "schemas": [],
        "components": components,
        "providers": providers,
        "gates": [],
    }


_MUTATION_DEFAULTS = {
    "memory_limit_bytes": 536_870_912,
    "sample_interval_seconds": 0.05,
    "capture_limit_bytes": 1_048_576,
}
_MUTATION_DEADLINE_SECONDS = 15


# inherits: hd=python/honest-test/honest-test.hd::_launch_bounded_child -> feature=specs/features/honest-test.feature::_launch_bounded_child launches and reaps the sampled source process -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_memory_limit
# hd: _launch_bounded_child
def _launch_bounded_child(source, bounds, *, deadline_seconds, include_exit_status=False):
    child = _start_mutation_child(_child_command(sys.executable, source))
    match child:
        case Exception():
            return _unbounded_child(f"Could not start a bounded source process: {child}")
        case {"code": _}:
            return child
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(child.stdout, selectors.EVENT_READ, 0)
            selector.register(child.stderr, selectors.EVENT_READ, 1)
            readers = {
                "clock": time.monotonic,
                "registered": selector.get_map,
                "exited": lambda: _mutation_child_exited(child, _wait_flags()),
                "rss": lambda timeout: _sample_group_rss(_sample_steps(child.pid, timeout)),
                "events": lambda wait: [(key, _read_chunk(key)) for key, _ in _read_mutation_events(selector, wait)],
                "unregister": selector.unregister,
                "unbounded": _unbounded_child,
            }

            # inherits: hd=python/honest-test/honest-test.hd::include_observation -> feature=python/honest-test/features/honest-test.feature::include_observation passes back the completed observation -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_deadline_and_group_cleanup
            # hd: include_observation
            def include_observation(steps):
                yield None, (yield from steps)

            steps = _observe_mutation_child(**bounds, deadline_seconds=deadline_seconds)
            program = include_observation(steps)
            result = None
            while (request := program.send(result))[0] is not None:
                operation, args = request
                result = readers[operation](*args)
            observation = request[1]
    finally:
        cleanup = _reap_group(child, _cleanup_steps(child.pid))
        child.stdout.close()
        child.stderr.close()
    match cleanup:
        case None:
            match include_exit_status and observation.get("completed") is True:
                case True:
                    return {**observation, "exit_status": child.returncode}
            return observation
        case _:
            return cleanup


# inherits: hd=python/honest-test/honest-test.hd::run_mutant_suite -> feature=specs/features/honest-test.feature::run_mutant_suite runs one source through the conformance suite out of process -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::run
# hd: run_mutant_suite
def run_mutant_suite(source, **settings):
    """Observe an isolated child through the deadline and sampled process-group memory bound."""
    bounds = {**_MUTATION_DEFAULTS, **settings}
    invalid = _validate_mutation_bounds(**bounds)
    match invalid is not None:
        case True:
            return invalid
    unavailable = _check_mutation_sampling(_pick(
        _supports_mutation_sampling(sys.platform),
        lambda: _sample_group_rss(_sample_steps(None, _MUTATION_DEADLINE_SECONDS)),
        lambda: None,
    ))
    return _pick(unavailable is not None, lambda: unavailable, lambda: _launch_bounded_child(source, bounds, deadline_seconds=_MUTATION_DEADLINE_SECONDS))


# inherits: hd=python/honest-test/honest-test.hd::run_suite -> feature=specs/features/honest-test.feature::run_suite drives the whole CLI run from source directory to report -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
# inherits: hd=python/honest-test/honest-test.hd::run_suite -> feature=specs/features/honest-test.feature::run_suite applies exact mutation spans in source with non-ASCII characters -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite_non_ascii_mutation_spans
# inherits: hd=python/honest-test/honest-test.hd::run_suite -> feature=specs/features/honest-test.feature::run_suite returns a parse Fault before importing any module -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite_parse_fault_before_import
# inherits: hd=python/honest-test/honest-test.hd::run_suite -> feature=specs/features/honest-test.feature::run_suite warns at most once per link and effect kind across every generated input -> test=python/honest-test/conformance/probe_run_suite_4t5.py::probe_run_suite_4t5
# hd: run_suite
def run_suite(src_dir):
    """Drive the whole CLI run over a source directory (section 11): resolve the config,
    read and parse each source, and when every file parses, load the modules and drive the
    pure core — enumerate, measure coverage, tally mutation, assemble the RunReport, print
    it and write coverage.json. A file that does not parse comes back as the Fault
    source_mutants answered, passed outward rather than swallowed."""
    # inherits: hd=python/honest-test/honest-test.hd::_is_fault -> feature=specs/features/honest-test.feature::_is_fault recognizes a source diagnostic with its problem field -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _is_fault
    def _is_fault(value):
        return "problem" in value

    # inherits: hd=python/honest-test/honest-test.hd::_first_fault -> feature=specs/features/honest-test.feature::_first_fault finds the first source diagnostic in input order -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _first_fault
    def _first_fault(sources):
        return min(filter(lambda pair: _is_fault(pair[1]), sources), key=lambda pair: "numeric_cause" in pair[1], default=None)

    # inherits: hd=python/honest-test/honest-test.hd::_vocab_coverage -> feature=specs/features/honest-test.feature::_vocab_coverage computes coverage for each live vocabulary -> test=python/honest-test/conformance/probe_run_suite_cwu.py::probe_run_suite_cwu
    # hd: _vocab_coverage
    def _vocab_coverage(live):
        counts = map(lambda vocab: len(enumerate_sets(vocab)), live["vocabularies"])
        return {str(index): coverage_ratio(count, count) for index, count in enumerate(counts)}

    # inherits: hd=python/honest-test/honest-test.hd::_mutation_tally -> feature=specs/features/honest-test.feature::_mutation_tally runs the baseline and candidate in order, tracking catches and memory-limited observations -> test=python/honest-test/conformance/probe_mutation_memory_cli.py::run
    # hd: _mutation_tally
    def _mutation_tally(sources):
        caught = 0
        total = 0
        undecided = []
        active = list(filter(lambda source: bool(source[2]), sources))
        match bool(active):
            case True:
                unavailable = _check_mutation_sampling(_pick(
                    _supports_mutation_sampling(sys.platform),
                    lambda: _sample_group_rss(_sample_steps(None, _MUTATION_DEADLINE_SECONDS)),
                    lambda: None,
                ))
                match unavailable is not None:
                    case True:
                        return unavailable
        baselines = []
        for path, text, mutants in active:
            baseline = _launch_bounded_child(text, bounds, deadline_seconds=_MUTATION_DEADLINE_SECONDS, include_exit_status=True)
            match is_fault(baseline):
                case True:
                    return baseline
            match baseline:
                case {"exit_status": status, "output": output}:
                    match status != 0:
                        case True:
                            not_run = [
                                {"source": str(source), "location": location, "observation": "not_run"}
                                for source, _, candidates in active for _, location in candidates
                            ]
                            return type_fault(
                                "mutation_baseline_failed",
                                f"Unchanged source {path} exited {status}. Fix the baseline and rerun.",
                                "server", [], {
                                    "baseline": {"source": str(path), "observation": "undecided",
                                                 "cause": "harness_fault", "exit_status": status, "output": output},
                                    "mutation_caught": 0, "mutation_total": len(not_run), "mutation_not_run": not_run,
                                },
                            )
            baselines.append((baseline, mutants))
        for baseline, mutants in baselines:
            for edit, location in mutants:
                total += 1
                match "completed" in baseline and baseline["completed"]:
                    case False:
                        observation = baseline
                    case _:
                        observation = _launch_bounded_child(edit["source"], bounds, deadline_seconds=_MUTATION_DEADLINE_SECONDS)
                match is_fault(observation):
                    case True:
                        return observation
                match "memory_limit" in observation:
                    case True:
                        undecided.append({"location": location, "memory_limit": observation["memory_limit"]})
                    case _:
                        verdict = classify_mutant_result(
                            baseline["output"], observation["output"], observation["completed"],
                        )
                        caught += _choose(verdict["verdict"] == "caught", 1, 0)
        return caught, total, undecided

    # inherits: hd=python/honest-test/honest-test.hd::_is_vocab -> feature=specs/features/honest-test.feature::_is_vocab recognizes a vocabulary record by its base types -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _is_vocab
    def _is_vocab(accepts):
        return hasattr(accepts, "get") and "base_types" in accepts

    # inherits: hd=python/honest-test/honest-test.hd::_checkable -> feature=specs/features/honest-test.feature::_checkable chooses non-boundary links that accept a vocabulary -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _checkable
    def _checkable(pair):
        return (not pair[1]["boundary"]) and _is_vocab(pair[1]["accepts"])

    # inherits: hd=python/honest-test/honest-test.hd::_link_findings -> feature=specs/features/honest-test.feature::_link_findings runs the link on independent manifests and checks result equality and input mutation -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _link_findings
    def _link_findings(link, accepts):
        findings = []
        for manifest in enumerate_sets(accepts):
            first = invoke_probe(link, copy.deepcopy(manifest))
            second = invoke_probe(link, copy.deepcopy(manifest))
            findings.extend(purity_findings(first, second))
            before = copy.deepcopy(manifest)
            invoke_probe(link, manifest)
            findings.extend(mutation_findings(before, manifest))
        return findings

    # inherits: hd=python/honest-test/honest-test.hd::_honesty_failures -> feature=specs/features/honest-test.feature::_honesty_failures tallies failure findings for checkable links -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _honesty_failures
    def _honesty_failures(live):
        checkable = filter(_checkable, zip(live["links"], live["link_declarations"]))
        findings = [found for link, decl in checkable for found in _link_findings(link, decl["accepts"])]
        return len(list(filter(lambda found: found["kind"] == "failure", findings)))

    # inherits: hd=python/honest-test/honest-test.hd::_contract_failures -> feature=specs/features/honest-test.feature::_contract_failures tallies downstream server rejections for the live chains -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _contract_failures
    def _contract_failures(live):
        checkable = filter(lambda entry: _is_vocab(entry["vocab"]), live["chain_declarations"])
        findings = []
        for entry in checkable:
            links = entry["links"]
            for upstream, downstream in zip(links, links[1:]):
                for case in enumerate_test_cases(entry["vocab"], entry["binding"]):
                    answer = invoke_probe(upstream, case)
                    rejected = _pick(
                        is_fault(answer),
                        lambda: False,
                        lambda: server_rejection(invoke_probe(downstream, answer)),
                    )
                    findings.extend(chain_contract_findings(rejected))
        return len(list(filter(lambda found: found["kind"] == "failure", findings)))

    # inherits: hd=python/honest-test/honest-test.hd::_machine_checks -> feature=specs/features/honest-test.feature::_machine_checks collects valid, invalid and adversarial transition findings -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _machine_checks
    def _machine_checks(machine):
        return test_valid_transitions(machine, transition) + test_invalid_transitions(machine, transition) + test_adversarial_state_machine(machine, transition)

    # inherits: hd=python/honest-test/honest-test.hd::_machine_failures -> feature=specs/features/honest-test.feature::_machine_failures tallies failure findings across live state machines -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _machine_failures
    def _machine_failures(live):
        findings = [found for machine in live["machines"] for found in _machine_checks(machine)]
        return len(list(filter(lambda found: found["kind"] == "failure", findings)))

    # inherits: hd=python/honest-test/honest-test.hd::_machine_adversarial_total -> feature=specs/features/honest-test.feature::_machine_adversarial_total counts the adversarial neighbors generated for states and events -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _machine_adversarial_total
    def _machine_adversarial_total(machine):
        return sum(
            len(set(adversarial_neighbors(name)).difference(members))
            for members in (machine["states"], machine["events"])
            for name in members
        )

    # inherits: hd=python/honest-test/honest-test.hd::_machine_adversarial_failures -> feature=specs/features/honest-test.feature::_machine_adversarial_failures counts unexpected adversarial transition results for one machine -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _machine_adversarial_failures
    def _machine_adversarial_failures(machine):
        return len(list(filter(lambda found: found["kind"] == "failure", test_adversarial_state_machine(machine, transition))))

    # inherits: hd=python/honest-test/honest-test.hd::_adversarial_rejected -> feature=specs/features/honest-test.feature::_adversarial_rejected counts adversarial inputs the live machines rejected -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _adversarial_rejected
    def _adversarial_rejected(live):
        total = sum(_machine_adversarial_total(machine) for machine in live["machines"])
        failures = sum(_machine_adversarial_failures(machine) for machine in live["machines"])
        return total - failures

    # inherits: hd=python/honest-test/honest-test.hd::_warnings -> feature=specs/features/honest-test.feature::_warnings counts warnings from monitored sample manifests -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _warnings
    def _warnings(live):
        checkable = filter(_checkable, zip(live["links"], live["link_declarations"]))
        findings = []
        for link, decl in checkable:
            manifests = list(enumerate_sets(decl["accepts"]))
            io_record = [
                observed
                for manifest in manifests
                for observed in read_monitored_link(io_monitor, link, manifest)
            ]
            call_record = [
                observed
                for manifest in manifests
                for observed in read_monitored_link(call_monitor, link, manifest)
            ]
            findings.extend(
                monitor_findings(link, io_record, "io")
                + monitor_findings(link, call_record, "nondeterminism")
            )
        return len(list(filter(lambda found: found["kind"] == "warning", findings)))

    # inherits: hd=python/honest-test/honest-test.hd::_predicate_findings -> feature=python/honest-test/features/honest-test.feature::_predicate_findings collects predicate generation failures -> test=python/honest-test/conformance/probe_run_suite.py::probe_predicate_generation
    # hd: _predicate_findings
    def _predicate_findings(live):
        source_nodes = {
            path.name: list(filter(lambda node: node.type in ("function_definition", "lambda"), walk(root)))
            for path, root in zip(paths, roots)
        }

        # inherits: hd=python/honest-test/honest-test.hd::_source_node -> feature=python/honest-test/features/honest-test.feature::_source_node matches a predicate by source line and name -> test=python/honest-test/conformance/probe_run_suite.py::probe_predicate_generation
        # hd: _source_node
        def _source_node(fn):
            code = fn.__code__
            candidates = _read_or(source_nodes, Path(code.co_filename).name, ())
            for node in candidates:
                parent = node.parent
                origin = _choose(parent.type == "decorated_definition", parent, node)
                match origin.start_point.row + 1 == code.co_firstlineno:
                    case True:
                        name = node.child_by_field_name("name")
                        match name is None or name.text.decode("utf-8") == code.co_name:
                            case True:
                                return node
            return None

        # inherits: hd=python/honest-test/honest-test.hd::_strategy -> feature=python/honest-test/features/honest-test.feature::_strategy follows a predicate delegate -> test=python/honest-test/conformance/probe_run_suite.py::probe_predicate_generation
        # hd: _strategy
        def _strategy(fn, visited):
            match inspect.isfunction(fn) and fn not in visited:
                case False:
                    return "external_lookup", None
            node = _source_node(fn)
            match node is None:
                case True:
                    return "external_lookup", None
            strategy = classify_predicate(node)
            match strategy:
                case "external_lookup":
                    for call in filter(lambda item: item.type == "call", walk(node)):
                        target = call.child_by_field_name("function")
                        match target.type:
                            case "identifier":
                                callee = fn.__globals__.get(target.text.decode("utf-8"))
                                resolved, body = _strategy(callee, visited | {fn})
                                match resolved != "external_lookup":
                                    case True:
                                        return resolved, body
            return strategy, node

        observations = []
        seen = set()
        vocabularies = live["vocabularies"] + [
            decl["accepts"] for decl in filter(lambda decl: _is_vocab(decl["accepts"]), live["link_declarations"])
        ]
        for vocab in vocabularies:
            for name, recognizer in vocab["base_types"].items():
                match recognizer["kind"]:
                    case "predicate":
                        fn = recognizer["fn"]
                    case _:
                        continue
                identity = (name, id(fn))
                match identity in seen:
                    case True:
                        continue
                seen.add(identity)
                strategy, body = _strategy(fn, set())
                settings = _read_or(supplied, name, {})
                configured = _read_or(settings, "strategy", strategy)
                supplied_inputs = supplied_cases(name, supplied)
                valid, invalid = supplied_inputs["valid"], supplied_inputs["invalid"]
                sampled = []
                supported = True
                match configured:
                    case "fibonacci" | "numeric":
                        floating = _read_or(settings, "float", body is not None and any(map(
                            lambda node: node.type == "float" or node.text == b"float", walk(body),
                        )))
                        scale = _choose(floating, 100, 1)
                        limit = _read_or(settings, "limit", 1_000_000 / scale)
                        scaled_limit = limit * scale
                        match 0 < scaled_limit < math.inf:
                            case True:
                                values = fibonacci_sequence(scaled_limit, _read_or(settings, "negative", True))
                                sampled = [_pick(floating, lambda: str(value / scale), lambda: str(value)) for value in values]
                            case _:
                                observations.append(_finding("failure", "predicate_case_failed", "Use a positive finite Fibonacci limit.", name))
                    case "length_bounded":
                        lengths = enumerate_lengths(body)
                        supported = bool(lengths["valid"] or lengths["invalid"])
                        valid = [*valid, *lengths["valid"]]
                        invalid = [*invalid, *lengths["invalid"]]
                    case "character_class":
                        sampled = ["", "a", "A", "0", "a0", "é", "Ω", "١", "²", "_", " "]
                    case "supplied_only":
                        pass
                    case _:
                        supported = False
                match not supported and supplied_inputs["missing"]:
                    case True:
                        observations.append(_finding("warning", "missing_supplied_values", "Supply valid and invalid inputs in honest-test.toml.", name))
                cases = [(value, True) for value in valid] + [(value, False) for value in invalid]
                for token, expected in cases + [(value, None) for value in sampled]:
                    try:  # honest: ignore HC-P002: invoke the adopter predicate at the case observation boundary
                        answer = invoke_probe(fn, token)
                    except Exception as error:
                        observations.append(_finding("failure", "predicate_case_failed", f"Input {token!r} raised {type(error).__name__}: {error}", name))
                        continue
                    boolean = answer is True or answer is False
                    match not boolean or (expected is not None and answer is not expected):
                        case True:
                            observations.append(_finding("failure", "predicate_case_failed", f"Input {token!r} expected {expected!r}, got {answer!r}.", name))
        return observations

    # inherits: hd=python/honest-test/honest-test.hd::_complete_run -> feature=specs/features/honest-test.feature::_complete_run measures the selected source and renders and records the report when observation is available -> test=python/honest-test/conformance/probe_mutation_memory_cli.py::run
    # hd: _complete_run
    def _complete_run(sources):
        tally = _mutation_tally(sources)
        match is_fault(tally):
            case True:
                return tally
        caught, total, undecided = tally
        stems = _module_stems(_module_files(src_dir))
        modules = _import_modules(src_dir, stems)
        live = _read_declarations(_module_inventory(src_dir, modules))
        permutations = sum(len(enumerate_sets(vocab)) for vocab in live["vocabularies"])
        coverage = build_coverage_report(_vocab_coverage(live), {}, {}, {})
        findings = _predicate_findings(live)
        for path, root in zip(paths, roots):
            findings.extend(_quality_findings(root, path.name, max_lines, max_mocks))
        for chain, entry in zip(live["chains"], live["chain_declarations"]):
            match _is_vocab(entry["vocab"]) and not entry["boundary"]:
                case True:
                    for manifest in enumerate_test_cases(entry["vocab"], entry["binding"]):
                        findings.extend(
                            {**finding, "location": entry["name"]}
                            for finding in run_idempotency_check(chain, manifest)
                        )
        for provider in live["providers"]:
            findings.extend(
                {**finding, "location": provider["name"]}
                for finding in run_auth_honesty_check(provider, auth_context)
            )
        components = live["components"]
        for first, second in combinations(components, 2):
            findings.extend(test_css_isolation(first, second))
        findings.extend(test_route_isolation(components))
        startups = list(filter(lambda component: "startup" in component, components))
        match bool(startups):
            case True:
                findings.extend(run_startup_isolation_check(startups, lambda component: component["startup"](component)))
        report = build_run_report(
            len(live["chains"]), len(live["links"]), len(live["vocabularies"]),
            permutations, _honesty_failures(live) + _contract_failures(live) + _machine_failures(live)
            + sum(item['kind'] == 'failure' for item in findings),
            _adversarial_rejected(live), _warnings(live)
            + sum(item['kind'] == 'warning' for item in findings), coverage, caught, total,
        )
        match bool(undecided):
            case True:
                report["mutation_undecided"] = undecided
        match bool(findings):
            case True:
                report["findings"] = findings
        evidence = _pick(bool(undecided), lambda: f"  mutation undecided: {json.dumps(undecided)}\n", lambda: "")
        details = "".join(
            f"  {finding['code']} ({finding['location']}): {finding['message']}\n"
            for finding in findings
        )
        match scaffolding is not None:
            case True:
                templates = Path(__file__).with_name("step_templates")
                for library in ("honest_protocol_steps", "honest_value_steps"):
                    write_scaffolding(scaffolding / f"{library}.py", read_template(templates / f"{library}.py.txt"))
                for entry in live["chain_declarations"]:
                    module, name = entry["module"], entry["name"]
                    links = [
                        {**link_meta(link), "name": link.__name__}
                        for link in entry["links"]
                    ]
                    generated = generate_scaffolding(f"{module}.{name}", links)
                    write_scaffolding(scaffolding / f"steps_{module}_{name}.py", generated)
        print_report(render_report(report) + evidence + details)
        write_coverage(report)
        return report

    config = read_config(str(Path(src_dir) / "honest-test.toml"))
    limits = _quality_limits(_read_or(config, "rules", {}), 10, 2)
    match limits:
        case {"code": _}:
            return limits
    max_lines, max_mocks = limits
    supplied = resolve_supplied_config(config)
    bdd = _read_or(config, "bdd", None)
    scaffolding = _pick(
        bdd is not None and _read_or(bdd, "auto_generate_scaffolding", True),
        lambda: Path(_read_or(bdd, "scaffolding_dir", "test_scaffolding")),
        lambda: None,
    )
    auth_context = _read_or(_read_or(config, "auth", {}), "context", {})
    runner = _read_or(config, "runner", {})
    match isinstance(runner, dict):
        case False:
            return type_fault("invalid_mutation_bounds", "The runner setting must be a TOML table.", "server", [], {})
    bounds = {key: _read_or(runner, key, default) for key, default in _MUTATION_DEFAULTS.items()}
    invalid_bounds = _validate_mutation_bounds(**bounds)
    match invalid_bounds is not None:
        case True:
            return invalid_bounds
    paths = sorted(Path(src_dir).glob("*.py"))
    texts = [read_source(str(path)) for path in paths]
    roots = [parse_source(text) for text in texts]
    sources_and_mutants = [(text, source_mutants(root, _convert_numbers(_numeric_steps(root)))) for text, root in zip(texts, roots)]
    fault = _first_fault(sources_and_mutants)
    outcomes = _pick(
        fault is not None,
        lambda: [],
        lambda: [
            (text, [apply_verified_mutation(text, index, mutant) for mutant in mutants])
            for (text, mutants), root in zip(sources_and_mutants, roots)
            for index in [build_mutation_span_index(root, text)]
        ],
    )
    files = [{"source": text, "applications": results} for text, results in outcomes]
    plan = plan_mutation_run(files)
    return _pick(
        fault is not None,
        lambda: fault[1],
        lambda: _pick(
            "runnable" in plan,
            lambda: _complete_run([
                (path, entry["source"], list(zip(entry["edits"], (mutant["location"] for mutant in mutants))))
                for path, entry, (_, mutants) in zip(paths, plan["runnable"], sources_and_mutants)
            ]),
            lambda: plan,
        ),
    )


# Re-export the names moved to the split files, so honest_check.io_boundary keeps its import
# surface: every caller, __init__, and conformance probe still resolves them here.
from .mutation_runner import (
    _check_mutation_sampling,
    _child_command,
    _cleanup_steps,
    _memory_ceiling_exceeded,
    _mutation_child_exited,
    _mutation_due,
    _observe_mutation_child,
    _read_chunk,
    _read_mutation_events,
    _reap_group,
    _sample_group_rss,
    _sample_steps,
    _start_mutation_child,
    _stop_mutation_group,
    _supports_mutation_sampling,
    _unbounded_child,
    _validate_mutation_bounds,
    _wait_flags,
)
from .monitors import (
    _available_call_target,
    call_monitor,
    check_test_body,
    emit_proof_event,
    io_monitor,
    print_report,
    run_body_check,
    run_cli,
    write_coverage,
    write_scaffolding,
)
