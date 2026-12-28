"""The call and IO monitor sub-core: io_monitor and call_monitor over the test body."""

import builtins
import importlib
import json
import sys
from pathlib import Path
from honest_test._util import _choose, _pick, _read_or
from honest_test.analyze import _convert_numbers, _numeric_steps, classify_mutant_result, parse_source, resolve_supplied_config, source_mutants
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
from .io_boundary import NONDETERMINISTIC_CALLS, run_suite


# inherits: hd=python/honest-test/honest-test.hd::io_monitor -> feature=specs/features/honest-test.feature::io_monitor records the link's I/O calls while leaving its result unchanged -> test=python/honest-test/conformance/probe_io_monitor.py::probe_io_monitor
# hd: io_monitor
def io_monitor(link, test_manifest):
    """The boundary-isolation monitor (section 4.4), the kind=io plug run_suite injects into
    verify_under_monitor. Record-and-restore instrumentation: it patches the known I/O
    functions so each records its own call name and then delegates to the real function, runs
    the link once, and restores every original in a finally — so the patch never leaks and no
    result changes. It returns the list of detected I/O call names, empty when the link did no
    I/O. All six targets — open, print, input and the three sys streams — are patched the one
    uniform way."""
    record = []

    # inherits: hd=python/honest-test/honest-test.hd::_wrap -> feature=specs/features/honest-test.feature::_wrap builds a wrapper that records the call name and delegates to the original -> test=python/honest-test/conformance/probe_io_monitor.py::probe_io_monitor
    # hd: _wrap
    def _wrap(name, original):
        # inherits: hd=python/honest-test/honest-test.hd::_recording -> feature=specs/features/honest-test.feature::_recording records a monitored call and delegates with the original arguments -> test=python/honest-test/conformance/probe_io_monitor.py::probe_io_monitor
        # hd: _recording
        def _recording(*args, **kwargs):
            record.append(name)
            return original(*args, **kwargs)
        return _recording

    # inherits: hd=python/honest-test/honest-test.hd::_install -> feature=specs/features/honest-test.feature::_install installs recording wrappers while retaining the original attributes for restoration -> test=python/honest-test/conformance/probe_io_monitor.py::probe_io_monitor
    # hd: _install
    def _install(owner, attr, wrapper):
        setattr(owner, attr, wrapper)

    # inherits: hd=python/honest-test/honest-test.hd::_restore -> feature=specs/features/honest-test.feature::_restore restores the original monitored attributes -> test=python/honest-test/conformance/probe_io_monitor.py::probe_io_monitor
    # hd: _restore
    def _restore(saved):
        for owner, attr, original in saved:
            setattr(owner, attr, original)
        return None

    targets = [
        (builtins, "open", "builtins.open"),
        (builtins, "print", "builtins.print"),
        (builtins, "input", "builtins.input"),
        (sys.stdout, "write", "sys.stdout.write"),
        (sys.stderr, "write", "sys.stderr.write"),
        (sys.stdin, "read", "sys.stdin.read"),
    ]

    saved = []
    for owner, attr, name in targets:
        original = getattr(owner, attr)
        _install(owner, attr, _wrap(name, original))
        saved.append((owner, attr, original))
    try:
        _invoke_monitored(link, test_manifest)
    finally:
        _restore(saved)
    return record


# inherits: hd=python/honest-test/honest-test.hd::_invoke_monitored -> feature=python/honest-test/features/honest-test.feature::_invoke_monitored runs the instrumented link once -> test=python/honest-test/conformance/probe_io_monitor.py::probe_io_monitor
# hd: _invoke_monitored
def _invoke_monitored(link, test_manifest):
    link(test_manifest)


_OPTIONAL_OS_CALLS = {"os.getlogin", "os.uname"}


# inherits: hd=python/honest-test/honest-test.hd::_available_call_target -> feature=specs/features/honest-test.feature::_available_call_target permits absent platform-specific bindings only -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
# hd: _available_call_target
def _available_call_target(target):
    name, owner, attr = target
    return name not in _OPTIONAL_OS_CALLS or hasattr(owner, attr)


# inherits: hd=python/honest-test/honest-test.hd::call_monitor -> feature=specs/features/honest-test.feature::call_monitor records the link's non-deterministic calls while leaving its result unchanged -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
# hd: call_monitor
def call_monitor(link, test_manifest):
    """Record concrete section 4.5 calls while preserving their behavior and bindings."""
    record = []
    saved = []

    # inherits: hd=python/honest-test/honest-test.hd::_wrap_call -> feature=specs/features/honest-test.feature::_wrap_call creates a forwarding wrapper for the concrete target -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
    # hd: _wrap_call
    def _wrap_call(name, original):
        # inherits: hd=python/honest-test/honest-test.hd::_record_call -> feature=specs/features/honest-test.feature::_record_call records the published name and forwards the call -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
        # hd: _record_call
        def _record_call(*args, **kwargs):
            record.append(name)
            return original(*args, **kwargs)
        return _record_call

    # inherits: hd=python/honest-test/honest-test.hd::_call_target -> feature=specs/features/honest-test.feature::_call_target resolves builtins, module attributes and the environment mapping method -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
    # hd: _call_target
    def _call_target(owner):
        match owner:
            case "":
                return builtins
            case "os.environ":
                return importlib.import_module("os").environ
            case _:
                return importlib.import_module(owner)

    # inherits: hd=python/honest-test/honest-test.hd::_install_calls -> feature=specs/features/honest-test.feature::_install_calls installs wrappers and saves binding ownership for restoration -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
    # hd: _install_calls
    def _install_calls(owner, attr, wrapper):
        setattr(owner, attr, wrapper)

    # inherits: hd=python/honest-test/honest-test.hd::_restore_calls -> feature=specs/features/honest-test.feature::_restore_calls restores bindings in reverse order and removes inherited-method overrides -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
    # hd: _restore_calls
    def _restore_calls():
        for owner, attr, original, direct in reversed(saved):
            match direct:
                case True:
                    setattr(owner, attr, original)
                case _:
                    delattr(owner, attr)

    targets = []
    for name in NONDETERMINISTIC_CALLS:
        module, _, attr = name.rpartition(".")
        targets.append((name, _call_target(module), attr))
    available = filter(_available_call_target, targets)
    try:
        for name, owner, attr in available:
            original = getattr(owner, attr)
            direct = attr in vars(owner)
            _install_calls(owner, attr, _wrap_call(name, original))
            saved.append((owner, attr, original, direct))
        _invoke_monitored(link, test_manifest)
    finally:
        _restore_calls()
    return record


# ---- doors -----------------------------------------------------------------


# inherits: hd=python/honest-test/honest-test.hd::run_cli -> feature=specs/features/honest-test.feature::run_cli opens the CLI door and drives the whole run -> test=python/honest-test/conformance/probe_run_cli.py::probe_run_cli
# hd: run_cli
def run_cli(src_dir):
    """The CLI door (section 11): hand src_dir to run_suite and return what it returned —
    the assembled RunReport, or the Fault run_suite passed outward. Raises nothing."""
    return run_suite(src_dir)


# inherits: hd=python/honest-test/honest-test.hd::check_test_body -> feature=specs/features/honest-test.feature::check_test_body refuses a test body that rebinds a call target -> test=python/honest-test/conformance/probe_check_test_body.py::probe_check_test_body
# hd: check_test_body
def check_test_body(collector):
    """The pytest collection-time hook (section 4.8): read the collected module's source
    through the injected collector, run the pure verdict, and return the rejections —
    raising collection_failure when the list is non-empty, so a test body that rebinds a
    call target at runtime does not run."""
    source = collector.path.read_text(encoding="utf-8")
    verdict = _collection_verdict(source)
    match verdict:
        case str():
            raise RuntimeError(verdict)
    return verdict


# inherits: hd=python/honest-test/honest-test.hd::_collection_verdict -> feature=python/honest-test/features/honest-test.feature::_collection_verdict reports both rebinding sites -> test=python/honest-test/conformance/probe_check_test_body.py::probe_check_test_body
# hd: _collection_verdict
def _collection_verdict(source):
    findings = body_findings(parse_source(source))
    return _pick(bool(findings), lambda: _collection_message(findings), lambda: findings)


# inherits: hd=python/honest-test/honest-test.hd::_collection_message -> feature=python/honest-test/features/honest-test.feature::_collection_message formats ordered rejection sites -> test=python/honest-test/conformance/probe_check_test_body.py::probe_check_test_body
# hd: _collection_message
def _collection_message(findings):
    sites = "; ".join(f"{finding['location']}: {finding['message']}" for finding in findings)
    return f"collection_failure: {sites}"


# inherits: hd=python/honest-test/honest-test.hd::run_body_check -> feature=specs/features/honest-test.feature::run_body_check reports runtime rebinding in supplied source -> test=python/honest-test/conformance/probe_run_body_check_runtime_rebinding.py::probe_run_body_check_runtime_rebinding
# inherits: hd=python/honest-test/honest-test.hd::run_body_check -> feature=specs/features/honest-test.feature::run_body_check runs the test-body verdict over one collected module's source -> test=python/honest-test/conformance/probe_run_body_check.py::probe_run_body_check
# hd: run_body_check
def run_body_check(source):
    """Run the test-body verdict over one collected module's source (section 4.8)."""
    return body_findings(parse_source(source))


# ---- sinks -----------------------------------------------------------------


# inherits: hd=python/honest-test/honest-test.hd::print_report -> feature=specs/features/honest-test.feature::print_report writes the rendered report text to stdout -> test=python/honest-test/conformance/probe_print_report.py::probe_print_report
# hd: print_report
def print_report(text):
    """Write the already-rendered report text to standard output (section 11)."""
    sys.stdout.write(text)
    return None


# inherits: hd=python/honest-test/honest-test.hd::write_coverage -> feature=specs/features/honest-test.feature::write_coverage writes the report's coverage as coverage.json -> test=python/honest-test/conformance/probe_write_coverage.py::probe_write_coverage
# hd: write_coverage
def write_coverage(report):
    """Write the report's CoverageReport as coverage.json (sections 11, 9.5)."""
    Path("coverage.json").write_text(json.dumps(report["coverage"]), encoding="utf-8")
    return None


# inherits: hd=python/honest-test/honest-test.hd::write_scaffolding -> feature=specs/features/honest-test.feature::write_scaffolding writes one do-not-edit scaffolding file -> test=python/honest-test/conformance/probe_write_scaffolding.py::probe_write_scaffolding
# hd: write_scaffolding
def write_scaffolding(path, source):
    """Write one do-not-edit scaffolding file into the configured scaffolding directory
    (sections 8.2, 10)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source, encoding="utf-8")
    return None


# inherits: hd=python/honest-test/honest-test.hd::emit_proof_event -> feature=specs/features/honest-test.feature::emit_proof_event emits one proof event through the injected observe runtime -> test=python/honest-test/conformance/probe_emit_proof_event.py::probe_emit_proof_event
# hd: emit_proof_event
def emit_proof_event(event, runtime):
    """Emit one hf.proof.checked event through the injected honest-observe runtime (section
    8.5). A pure local run with no runtime wired emits nothing; here a runtime is present."""
    runtime("hf.proof.checked", event)
    return None
