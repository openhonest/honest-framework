# bootstrap-exempt: root conformance harness; the subagent chain cannot produce the aggregator that wires the per-scenario laws files into one gate entry.
"""honest-observe conformance runner (core unit).

honest-observe's portable contract (suite.json) is value_cases over its data-pure functions whose
whole output the feature scenario fixes -- extract_auth, extract_meta, build_event (the ok arm),
matches, apply_projection -- checked centrally by value-check.py (honest-test section 8.6). apply_projection
takes a fold Callable, so the value map exposes a fixture fold (count_fold) a value case can $ref.

The behavioural checks a value case cannot express -- the I/O emit path and the transactional-append
path driven against a REAL in-memory sqlite event log, the Fault arms, the projection and metric
handles, the hlc rules, the identity fold and resolve, request_canonical, event_log_schema -- live in
the per-scenario laws files beside this runner, named laws_<subject>.py (one scenario per file so the
test-author fan-out never collides). laws_ho.py carries the emit path and the structural invariants;
each new scenario adds its own laws_<subject>.py. This runner discovers and runs every laws_*.py, so
coverage-all, which executes this file under branch coverage, exercises every scenario's test.

Each laws_*.py exposes either a run() returning an exit code (0 green, non-zero red) or one or more
probe_*() functions returning a list of failure strings; a probe may be async. This runner handles
both shapes and treats an import error, a raised exception, a truthy run() code, or a non-empty probe
result as a red for that scenario.

  uv run --package honest-observe python honest-observe/conformance/run_conformance.py
"""

import asyncio
import importlib
import inspect
import pathlib

import honest_observe as _ho

_HERE = pathlib.Path(__file__).resolve().parent
_SKIP = {"run_conformance"}


def _count_fold(state, event):
    """A fixture fold a value case $refs to reach apply_projection, which takes a fold Callable. It
    counts every event folded in -- state + 1 -- so the value case asserts a plain, non-circular
    projection count. Fixture, not gated library code."""
    return state + 1


# The value-oracle function map proof_run and value-check.py read: the module's public callables, the
# internal pure functions whose whole output a value case fixes (reached by invokes, so importable but
# not in __all__ -- extract_auth, extract_meta, build_event, matches -- exposed by name exactly as
# honest-auth exposes auth_fault and its outcome checkers), plus the fixture fold. A value case whose
# function is absent from this map is silently skipped by value-check, the silent-miss P16 names, so the
# map is closed over every function a suite.json case names rather than left to __all__ alone.
_INTERNAL_VALUE_FUNCTIONS = ["observe_fault", "extract_auth", "extract_meta", "build_event", "matches"]
_VALUE_FUNCTIONS = {
    **{name: getattr(_ho, name) for name in getattr(_ho, "__all__", []) if callable(getattr(_ho, name, None))},
    **{name: getattr(_ho, name) for name in _INTERNAL_VALUE_FUNCTIONS},
    "count_fold": _count_fold,
}


def _resolve(value):
    """A probe may be sync or async; run a coroutine to its result."""
    if inspect.iscoroutine(value):
        return asyncio.run(value)
    return value


def _run_fragment(name):
    """Import and run one laws_<subject>.py; return a list of failure strings (empty when green)."""
    try:
        module = importlib.import_module(name)
    except Exception as exc:  # the red of an unbuilt module is an import failure on its function
        return [f"{name}: import failed: {exc!r}"]

    if hasattr(module, "run"):
        try:
            code = _resolve(module.run())
        except Exception as exc:
            return [f"{name}.run() raised: {exc!r}"]
        return [] if not code else [f"{name}.run() -> {code}"]

    probes = [getattr(module, n) for n in dir(module) if n.startswith("probe_") and callable(getattr(module, n))]
    if not probes:
        return [f"{name}: no run() and no probe_* function"]

    failures = []
    for probe in probes:
        try:
            result = _resolve(probe())
        except Exception as exc:
            failures.append(f"{name}.{probe.__name__} raised: {exc!r}")
            continue
        if result:
            for item in result:
                failures.append(f"{name}.{probe.__name__}: {item}")
    return failures


def run(_suite_path=None):
    """Discover and run every per-scenario laws file beside this runner (laws_ho.py and each
    laws_<subject>.py). 0 when all green, 1 when any is red. The portable value cases are checked
    separately by value-check.py off _VALUE_FUNCTIONS."""
    failures = []
    for path in sorted(_HERE.glob("laws_*.py")):
        if path.stem in _SKIP:
            continue
        failures.extend(_run_fragment(path.stem))
    for line in failures:
        print(line)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(run())
