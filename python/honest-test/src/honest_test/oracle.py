"""The value-oracle engine (spec section 8.6): a sibling module's conformance runner
enters evaluate_case to run one portable suite case and compare the function's output
against the known-good value. resolve_call is pure (reads the map, runs nothing);
_execute_calls runs each prepared application at the boundary;
compare_output is the pure verdict.
"""

import asyncio

from honest_type import err, fault, ok

from honest_test._util import _choose, _pick, _read_or

_MISSING = object()
_value_kind = lambda value: _choose(hasattr(value, "get") and "$ref" in value, "ref", _choose(hasattr(value, "get") and "$call" in value, "call", _choose(hasattr(value, "get"), "mapping", _choose(hasattr(value, "append"), "list", "scalar"))))


# inherits: hd=python/honest-test/honest-test.hd::resolve_call -> feature=specs/features/honest-test.feature::resolve_call resolves one suite case into a runnable ResolvedCall -> test=python/honest-test/conformance/probe_resolve_call.py::probe_resolve_call
# hd: resolve_call
def resolve_call(case, function_map):
    """Resolve one suite case against the function map into a runnable ResolvedCall (section
    8.6): a literal is itself, a $ref is looked up to its callable, and a $call becomes a
    resolved application node carrying its looked-up callable and its own resolved
    arguments. Returns a honest-test Fault when any name is not in the map. It runs no
    code: resolution only reads the map."""
    faults = []

    # inherits: hd=python/honest-test/honest-test.hd::_lookup -> feature=python/honest-test/features/honest-test.feature::_lookup looks up a named function -> test=python/honest-test/conformance/probe_resolve_call.py::probe_resolve_call
    # hd: _lookup
    def _lookup(name):
        found = _read_or(function_map, name, _MISSING)
        return _pick(
            found is _MISSING,
            lambda: _record_fault(name),
            lambda: found,
        )

    # inherits: hd=python/honest-test/honest-test.hd::_record_fault -> feature=python/honest-test/features/honest-test.feature::_record_fault records the missing function name -> test=python/honest-test/conformance/probe_resolve_call.py::probe_resolve_call
    # hd: _record_fault
    def _record_fault(name):
        trouble = {
            "problem": f"the value-oracle case named {name!r}, which the function map does not hold",
            "remedy": f"add {name!r} to the suite's function map so the oracle can resolve it",
        }
        faults.append(trouble)
        return trouble

    # inherits: hd=python/honest-test/honest-test.hd::_resolve -> feature=python/honest-test/features/honest-test.feature::_resolve resolves nested references -> test=python/honest-test/conformance/probe_resolve_call.py::probe_resolve_call
    # hd: _resolve
    def _resolve(value):
        handlers = {
            "scalar": lambda v: v,
            "list": lambda v: [_resolve(element) for element in v],
            "mapping": lambda v: {key: _resolve(inner) for key, inner in v.items()},
            "ref": lambda v: _lookup(v["$ref"]),
            "call": lambda v: {"$call": _lookup(v["$call"]), "args": [_resolve(argument) for argument in v["args"]]},
        }
        return handlers[_value_kind(value)](value)

    # inherits: hd=python/honest-test/honest-test.hd::_resolve_args -> feature=python/honest-test/features/honest-test.feature::_resolve_args preserves positional argument order -> test=python/honest-test/conformance/probe_resolve_call.py::probe_resolve_call
    # hd: _resolve_args
    def _resolve_args():
        return _pick(
            "args" in case,
            lambda: [_resolve(argument) for argument in case["args"]],
            lambda: _pick("input" in case, lambda: [_resolve(case["input"])], lambda: []),
        )

    function = _lookup(case["function"])
    args = _resolve_args()
    kwargs = {name: _resolve(value) for name, value in _read_or(case, "kwargs", {}).items()}
    expected = _resolve(case["expected"])
    return _pick(
        len(faults) > 0,
        lambda: faults[0],
        lambda: {"function": function, "args": args, "kwargs": kwargs, "expected": expected},
    )


# inherits: hd=python/honest-test/honest-test.hd::run_resolved_call -> feature=specs/features/honest-test.feature::run_resolved_call runs one resolved call at the engine's boundary -> test=python/honest-test/conformance/probe_run_resolved_call.py::probe_run_resolved_call
# hd: run_resolved_call
def run_resolved_call(resolved):
    """Run one resolved value-oracle call at the engine's boundary (section 8.6): apply each
    $call application bottom-up, invoke the function under test by positional or keyword
    arguments, and drive an awaitable result to completion so an async function is
    checkable, returning the finished value."""
    return _execute_calls(_call_steps(resolved))


# inherits: hd=python/honest-test/honest-test.hd::_apply -> feature=python/honest-test/features/honest-test.feature::_apply requests nested applications before their parents -> test=python/honest-test/conformance/probe_run_resolved_call.py::probe_run_resolved_call
# hd: _apply
def _apply(value):
    match hasattr(value, "get") and "$call" in value:
        case True:
            arguments = []
            for argument in value["args"]:
                arguments.append((yield from _apply(argument)))
            return (yield value["$call"], arguments, {})
    return value


# inherits: hd=python/honest-test/honest-test.hd::_call_steps -> feature=python/honest-test/features/honest-test.feature::_call_steps prepares positional applications before keyword applications -> test=python/honest-test/conformance/probe_run_resolved_call.py::probe_run_resolved_call
# hd: _call_steps
def _call_steps(resolved):
    args = []
    kwargs = {}
    for argument in resolved["args"]:
        args.append((yield from _apply(argument)))
    for name, value in resolved["kwargs"].items():
        kwargs[name] = yield from _apply(value)
    yield resolved["function"], args, kwargs
    yield None


# inherits: hd=python/honest-test/honest-test.hd::_execute_calls -> feature=python/honest-test/features/honest-test.feature::_execute_calls drives each requested coroutine to completion -> test=python/honest-test/conformance/probe_run_resolved_call.py::probe_run_resolved_call
# hd: _execute_calls
def _execute_calls(steps):
    result = None
    while (request := steps.send(result)) is not None:
        function, args, kwargs = request
        result = function(*args, **kwargs)
        match asyncio.iscoroutine(result):
            case True:
                result = asyncio.run(result)
    return result


# inherits: hd=python/honest-test/honest-test.hd::compare_output -> feature=specs/features/honest-test.feature::compare_output judges one value-oracle output against the known-good value -> test=python/honest-test/conformance/probe_compare_output.py::probe_compare_output
# hd: compare_output
def compare_output(output, expected):
    """Judge one value-oracle output against the known-good value (section 8.6): ok carrying
    the output when it equals the expected value, err carrying an expected-vs-got fault when
    they differ. The output is compared whole."""
    return _pick(
        output == expected,
        lambda: ok(output),
        lambda: err(fault("value_mismatch", f"expected {expected!r}, got {output!r}", "server", [], {"expected": expected, "got": output})),
    )


# inherits: hd=python/honest-test/honest-test.hd::run_case -> feature=specs/features/honest-test.feature::run_case drives the value-oracle sequence for one case -> test=python/honest-test/conformance/probe_run_case.py::probe_run_case
# hd: run_case
def run_case(case, function_map):
    """Drive the value-oracle sequence for one case (section 8.6): resolve it, pass a
    resolution Fault outward and run nothing, otherwise run the resolved call at the
    boundary and judge the output against the resolved expected value."""
    resolved = resolve_call(case, function_map)
    is_fault = hasattr(resolved, "get") and "problem" in resolved
    return _pick(
        is_fault,
        lambda: resolved,
        lambda: compare_output(_execute_calls(_call_steps(resolved)), resolved["expected"]),
    )


# inherits: hd=python/honest-test/honest-test.hd::evaluate_case -> feature=specs/features/honest-test.feature::evaluate_case opens the value-oracle door to run one portable suite case -> test=python/honest-test/conformance/probe_evaluate_case.py::probe_evaluate_case
# hd: evaluate_case
def evaluate_case(case, function_map):
    """The value-oracle door (section 8.6): hand the case and the function map to run_case
    and return what it returned — an ok Result, an err Result, or a honest-test Fault."""
    return run_case(case, function_map)
