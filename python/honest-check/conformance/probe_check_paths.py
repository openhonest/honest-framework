# scenario: check_paths
# inherits: hd=python/honest-check/honest-check.hd::check_paths -> feature=specs/features/honest-check.feature::check_paths
"""Exercise the public startup query with real sources and a parser stop."""

from contextlib import chdir, redirect_stderr, redirect_stdout
from inspect import Parameter, signature
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from honest_check import check_paths, orchestrate
from honest_parse import parse

_FIXTURES = {
    "clean.py": b"answer = 42\n",
    "broken.py": b"p = chain(links=[])\nbroken =\n",
    "info.py": b'v = vocabulary({"a": {1}, "b": lambda x: x == 1})\n',
}
_SYNTAX = {
    "rule_id": "HC-SYN",
    "severity": "error",
    "message": "source does not parse",
    "source_location": "broken.py",
    "context": "",
    "fixable": False,
}
_INFO = {
    "rule_id": "HC011",
    "severity": "info",
    "message": "predicate recognizer cannot be sampled statically; see the runtime check",
    "source_location": "info.py:1:5",
    "context": 'v = vocabulary({"a": {1}, "b": lambda x: x == 1})',
    "fixable": False,
}
_MIXED = ("clean.py", "broken.py", "info.py")
_CASES = (
    ("empty", (), "error", [], []),
    ("clean", ("clean.py",), "error", [], []),
    ("mixed/error", _MIXED, "error", [_SYNTAX, _INFO], [_SYNTAX]),
    ("mixed/info", _MIXED, "info", [_SYNTAX, _INFO], [_SYNTAX, _INFO]),
)


def _query(label, paths, severity):
    stdout, stderr = StringIO(), StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        result = check_paths(paths=list(paths), severity=severity)
    checks = (
        (stdout.getvalue() == "", f"{label}: expected empty stdout"),
        (stderr.getvalue() == "", f"{label}: expected empty stderr"),
    )
    failures = []
    for passed, message in checks:
        failures.extend({True: (), False: (message,)}[passed])
    return result, failures


def probe_check_paths() -> list[str]:
    """The direct export returns exact findings or the original failure silently."""
    failures = []
    match check_paths is orchestrate.check_paths:
        case False:
            failures.append("binding: expected the direct orchestrate.check_paths export")
    parameters = [
        (parameter.name, parameter.kind, parameter.default)
        for parameter in signature(check_paths).parameters.values()
    ]
    expected_parameters = [
        (name, Parameter.POSITIONAL_OR_KEYWORD, Parameter.empty)
        for name in ("paths", "severity")
    ]
    match parameters == expected_parameters:
        case False:
            return [*failures, "binding: expected exactly two required parameters, paths and severity"]

    with TemporaryDirectory() as directory, chdir(directory):
        Path("honest-check.toml").write_bytes(b"[rules]\n")
        for path, source in _FIXTURES.items():
            Path(path).write_bytes(source)

        for label, paths, severity, all_findings, blocking in _CASES:
            result, output_failures = _query(label, paths, severity)
            failures.extend(output_failures)
            match result:
                case {"all": list(observed_all), "blocking": list(observed_blocking), **extra}:
                    checks = (
                        (not extra, "expected StartupFindings"),
                        (observed_all == all_findings, "unexpected all findings"),
                        (observed_blocking == blocking, "unexpected blocking findings"),
                    )
                    for passed, message in checks:
                        failures.extend({True: (), False: (f"{label}: {message}",)}[passed])
                case _:
                    failures.append(f"{label}: expected StartupFindings")

        # The normal .py grammar recovers. Supply the explicit-grammar stop at
        # the declared reader boundary while keeping the real parser envelope.
        envelope = parse(Path("broken.py").read_bytes(), "zzz")

        def supplied_reader(source, grammar):
            match source == _FIXTURES["broken.py"]:
                case True:
                    return envelope
                case False:
                    return parse(source, grammar)

        with patch.object(orchestrate, "read_parsed_tree", supplied_reader):
            result, output_failures = _query("parser stop", ("broken.py",), "error")
        failures.extend(output_failures)
        match result is envelope:
            case False:
                failures.append("parser stop: expected the original parser failure")
    return failures
