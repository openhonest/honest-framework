"""The I/O boundary (section 8): the only module that reads the filesystem or touches argv and stdout.

`main` is the command-line door: it hands the argument vector to `run_cli` and returns the exit
code. `run_cli` is the orchestrator the door hands to: it builds the registry from the `--steps`
modules, discovers the `.feature` files under the path, reads and runs each one, prints the reports,
and returns 0 iff nothing failed. `_discover_features`, `_load_steps` and `read_feature_source` are
the readers that touch the world; `print_report` is the stdout sink; the running itself is pure
(`run_feature` in run.py). Everything in sections 2-7, and the running, is pure, so the impurity is
confined here, to the door, the orchestrator, the three readers, and the sink.
"""

import argparse
import importlib
import sys
import time
from pathlib import Path

from honest_gherkin.registry import empty_registry
from honest_gherkin.run import run_feature


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::_now_ms -> feature=specs/features/honest-gherkin.feature::_now_ms reads the wall clock in milliseconds -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_run
# hd: _now_ms
def _now_ms():
    """Read the wall clock in milliseconds (section 6.2): the one impure seam in the run model.
    A spoke may stub it to return 0 for fully repeatable runs."""
    return time.perf_counter() * 1000.0


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::read_feature_source -> feature=specs/features/honest-gherkin.feature::read_feature_source reads one feature file's text from disk -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: read_feature_source
def read_feature_source(path):
    """Read one .feature file's full text (section 8). I/O: the reader behind run_cli's per-file
    run. It only reads; parsing and running are pure and happen in run_feature."""
    return Path(path).read_text(encoding="utf-8")


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::print_report -> feature=specs/features/honest-gherkin.feature::print_report writes one feature report's summary to stdout -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: print_report
def print_report(report):
    """Write one feature report's summary line to stdout (section 8.1). I/O: the sink the
    orchestrator hands each finished report to, so the orchestrator itself prints nothing."""
    print(f"{report['source_path']}: {report['total_passed']} passed, {report['total_failed']} failed")


# inherits: hd=python/honest-gherkin/honest-gherkin-cli.hd::_discover_features -> feature=specs/features/honest-gherkin.feature::_discover_features lists the feature file paths under a path -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: _discover_features
def _discover_features(path):
    """Expand a path into the .feature files to run (section 8.1): a directory is searched
    recursively, a single file is taken as-is. I/O."""
    root = Path(path)
    match root.is_dir():
        case True:
            return sorted(filter(Path.is_file, root.rglob("*.feature")))
    is_feature_file = root.is_file() and root.suffix == ".feature"
    return {True: [root], False: None}[is_feature_file]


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
    """The orchestrator the CLI door hands the argument vector to (section 8.1). It parses the
    arguments, builds the registry from the --steps modules with _load_steps, discovers the
    .feature files under the path with _discover_features, reads each one with read_feature_source
    and runs it with the pure run_feature, writes each report with print_report, and returns 0 iff
    total_failed is 0 across all features, else 1."""
    parser = argparse.ArgumentParser(prog="honest-gherkin")
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run", help="run a .feature file or a directory of them")
    run_parser.add_argument("path", help="a .feature file or a directory searched recursively")
    run_parser.add_argument("--steps", action="append", default=[], help="dotted step-module path (repeatable)")
    args = parser.parse_args(list(argv))

    paths = _discover_features(args.path)
    match paths:
        case None:
            run_parser.error(f"{args.path}: expected an existing .feature file or directory")
    registry = _load_steps(args.steps, empty_registry())
    reports = [
        run_feature(read_feature_source(str(path)), str(path), registry, _now_ms)
        for path in paths
    ]
    for report in reports:
        print_report(report)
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


if __name__ == "__main__":
    raise SystemExit(entry_point())
