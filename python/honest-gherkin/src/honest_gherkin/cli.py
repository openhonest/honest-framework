# The CLI reads feature sources and step modules, invokes the pure Gherkin
# engine, and writes one summary for each feature.
#
# The command shares argument handling across the installed script and the
# Python module entry. The output and filesystem access stay at the edge.
#
# Clock samples are injected into the engine in milliseconds. The underlying
# reader reports raw seconds from the monotonic clock.


import argparse
import importlib
import sys
import time
from pathlib import Path

from honest_gherkin.discovery import _discover_features
from honest_gherkin.registry import empty_registry
from honest_gherkin.run import run_feature


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::_now_ms -> feature=specs/features/honest-gherkin.feature::_now_ms reads the wall clock in milliseconds -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_run
# hd: _now_ms
def _now_ms():
    """Read the wall clock in milliseconds (section 6.2): the one impure seam in the run model.
    A spoke may stub it to return 0 for fully repeatable runs."""
    return _read_clock_seconds() * 1000.0


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::read_feature_source -> feature=specs/features/honest-gherkin.feature::read_feature_source reads one feature file's text from disk -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: read_feature_source
def read_feature_source(path):
    """Read one .feature file's full text (section 8). I/O: the reader behind run_cli's per-file
    run. It only reads; parsing and running are pure and happen in run_feature."""
    return Path(path).read_text(encoding="utf-8")


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::print_report -> feature=specs/features/honest-gherkin.feature::print_report writes one feature report's summary to stdout -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: print_report
def print_report(report):
    # Direct library callers give the same report record the CLI receives
    # from the engine, and get the same summary line on stdout.
    return _present_report(report)


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::_read_feature_paths -> feature=python/honest-gherkin/features/honest-gherkin.feature::_read_feature_paths delegates the requested path to feature discovery -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: _read_feature_paths
def _read_feature_paths(path):
    return _discover_features(path)


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::_load_steps -> feature=specs/features/honest-gherkin.feature::_load_steps imports the step modules and builds the registry -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: _load_steps
def _load_steps(module_paths, registry):
    """Thread the registry through each --steps module's register(registry) builder (section 8.2),
    in order. Each module exports register only, with no global and no decorator. I/O (imports
    modules)."""
    for dotted in module_paths:
        module = importlib.import_module(dotted)
        registry = module.register(registry)
    return registry


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::run_cli -> feature=specs/features/honest-gherkin.feature::run_cli sequences the CLI run and returns the exit code -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: run_cli
def run_cli(argv):
    # Validate the requested path before importing any steps. The engine runs
    # each feature against one registry and the injected monotonic clock.
    # Each formatted report has exactly one write to stdout.
    #
    # Usage errors exit 2. Completed runs exit 1 only when a feature failed.
    parser = argparse.ArgumentParser(prog="honest-gherkin")
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run", help="run a .feature file or a directory of them")
    run_parser.add_argument("path", help="a .feature file or a directory searched recursively")
    run_parser.add_argument("--steps", action="append", default=[], help="dotted step-module path (repeatable)")
    args = parser.parse_args(list(argv))

    paths = _read_feature_paths(args.path)
    match paths:
        case None:
            run_parser.error(f"{args.path}: expected an existing .feature file or directory")
    registry = _load_steps(args.steps, empty_registry())
    reports = [
        run_feature(read_feature_source(str(path)), str(path), registry, _now_ms)
        for path in paths
    ]
    for report in reports:
        _write_summary(_report_summary(report))
    return int(bool(sum(report["total_failed"] for report in reports)))


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::main -> feature=specs/features/honest-gherkin.feature::main hands argv to the orchestrator and returns the exit code -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: main
def main(argv):
    """The command-line door (section 8.1). It carries only I/O: it hands the argument vector to
    run_cli and returns the exit code run_cli decides. The process entry obtains its own arguments."""
    return run_cli(argv)


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::entry_point -> feature=specs/features/honest-gherkin.feature::entry_point forwards process arguments and returns the CLI verdict -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_entry_point
# hd: entry_point
def entry_point():
    return run_cli(sys.argv[1:])


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::_read_clock_seconds -> feature=python/honest-gherkin/features/honest-gherkin.feature::_read_clock_seconds reads the raw monotonic clock sample -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_run
# hd: _read_clock_seconds
def _read_clock_seconds():
    return time.perf_counter()


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::_report_summary -> feature=python/honest-gherkin/features/honest-gherkin.feature::_report_summary formats a feature report -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: _report_summary
def _report_summary(report):
    return f"{report['source_path']}: {report['total_passed']} passed, {report['total_failed']} failed"


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::_write_summary -> feature=python/honest-gherkin/features/honest-gherkin.feature::_write_summary writes the prepared line to stdout -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: _write_summary
def _write_summary(summary):
    print(summary)


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::_present_report -> feature=python/honest-gherkin/features/honest-gherkin.feature::_present_report coordinates report formatting and output -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: _present_report
def _present_report(report):
    _write_summary(_report_summary(report))


if __name__ == "__main__":
    raise SystemExit(entry_point())
