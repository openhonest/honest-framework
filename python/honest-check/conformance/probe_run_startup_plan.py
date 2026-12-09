# scenario: _run_startup completes after ordered intact and recovered input
# inherits: hd=python/honest-check/honest-check.hd::_run_startup -> feature=specs/features/honest-check.feature::_run_startup completes after ordered intact and recovered input
"""Observe the prepared startup route over real files and the published parser."""

import contextlib
import io
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check.errors import HonestCheckError
from honest_parse import parse

_SOURCES = {
    "clean.py": b"answer = 42\n",
    "broken.py": b"p = chain(links=[])\nbroken =\n",
    "info.py": b'v = vocabulary({"a": {1}, "b": lambda x: x == 1})\n',
}
_CONFIG = b"[rules]\n"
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
_SYNTAX_TEXT = "broken.py: error HC-SYN: source does not parse"
_FULL_TEXT = (
    _SYNTAX_TEXT + "\n"
    "info.py:1:5: info HC011: predicate recognizer cannot be sampled statically; see the runtime check"
)
_MIXED = ("clean.py", "broken.py", "info.py")
_FINDINGS = [_SYNTAX, _INFO]
_EXIT = [(SystemExit, int, 1)]
_CASES = (
    ("ordered halt", ("clean.py", "broken.py"), "error", "halt", None, [_SYNTAX_TEXT], _EXIT),
    ("empty halt", (), "error", "halt", [], [""], []),
    ("mixed query error", _MIXED, "error", None, {"all": _FINDINGS, "blocking": [_SYNTAX]}, [], []),
    ("mixed query info", _MIXED, "info", None, {"all": _FINDINGS, "blocking": _FINDINGS}, [], []),
    ("empty query", (), "error", None, {"all": [], "blocking": []}, [], []),
    ("mixed warn", _MIXED, "error", "warn", _FINDINGS, [_SYNTAX_TEXT], []),
    ("mixed raise", _MIXED, "error", "raise", None, [], [(HonestCheckError, (_FULL_TEXT,), _FULL_TEXT, False)]),
    ("mixed unknown", _MIXED, "error", "continue", _FINDINGS, [_SYNTAX_TEXT], []),
    ("mixed halt", _MIXED, "error", "halt", None, [_SYNTAX_TEXT], _EXIT),
    *(
        (f"{path} {action}", (path,), "error", action, findings, lines, [])
        for path, findings in (("clean.py", []), ("info.py", [_INFO]))
        for action, lines in (("raise", []), ("warn", [""]), ("halt", [""]), ("continue", [""]))
    ),
)
_STAGES = {
    "load_config", "resolve_rule_config", "advance_parse", "assemble_context",
    "check_source", "severity_rank", "blocking_findings", "startup_terminal_policy",
}


def _observe(route, paths, severity, action):
    trace = []
    stdout = io.StringIO()
    stderr = io.StringIO()

    def observe(frame, event, _result):
        name = frame.f_code.co_name
        module = frame.f_globals["__name__"]
        args = frame.f_locals
        match event, frame.f_code is parse.__code__, frame.f_code is tomllib.loads.__code__:
            case "call", True, _:
                trace.append(("parse", args["source"], args["language"]))
            case "call", _, True:
                trace.append(("config", args["s"]))
            case "call", _, _:
                match module.startswith("honest_check."), name, name in _STAGES:
                    case True, "read_source", _:
                        trace.append(("read_source", args["path"]))
                    case True, "read_parsed_tree", _:
                        trace.append(("read_parsed_tree", args["source"], args["grammar"]))
                    case True, "write_startup_error", _:
                        trace.append(("write_startup_error", args["text"]))
                    case True, stage, True:
                        trace.append(stage)

    previous = sys.getprofile()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:  # honest: ignore HC-P002: observe an unexpected exception at the probe boundary
            sys.setprofile(observe)
            plan = route(paths=list(paths), severity=severity, on_error=action)
        except (Exception, SystemExit) as exc:
            return None, trace, stdout.getvalue(), stderr.getvalue(), exc
        finally:
            sys.setprofile(previous)
    return plan, trace, stdout.getvalue(), stderr.getvalue(), None


def _expected_trace(paths, sources, lines):
    trace = ["load_config", ("config", _CONFIG.decode()), "resolve_rule_config"]
    for path in paths:
        trace.extend((
            ("read_source", path), ("read_parsed_tree", sources[path], "python"),
            ("parse", sources[path], "python"),
            "advance_parse", "assemble_context", "check_source",
        ))
    trace.extend(("severity_rank", "blocking_findings"))
    trace.append("startup_terminal_policy")
    trace.extend(("write_startup_error", line) for line in lines)
    return trace


def _exception_signature(exc):
    match exc:
        case SystemExit():
            return exc.__class__, exc.code.__class__, exc.code
        case HonestCheckError():
            return exc.__class__, exc.args, str(exc), hasattr(exc, "parse_failure")
        case _:
            return exc.__class__, exc.args


def _check_case(route, label, sources, paths, severity, action, value, lines, exceptions):
    with TemporaryDirectory() as directory, contextlib.chdir(directory):
        Path("honest-check.toml").write_bytes(_CONFIG)
        for path, source in sources.items():
            Path(path).write_bytes(source)
        plan, trace, stdout, stderr, escaped = _observe(route, paths, severity, action)

    expected_trace = _expected_trace(paths, sources, lines)
    expected_stderr = "".join(line + "\n" for line in lines)
    failures = []
    for field, actual, expected in (
        ("startup trace", trace, expected_trace),
        ("stdout", stdout, ""),
        ("stderr", stderr, expected_stderr),
    ):
        failures.extend({True: (), False: (f"{label}: {field} {actual!r} != {expected!r}",)}[actual == expected])
    match escaped:
        case BaseException():
            failures.append(f"{label}: route raised {escaped.__class__.__name__}{escaped.args!r}")
            return failures

    match plan:
        case {"value": actual, "stderr_lines": list(payloads), "exceptions": list(prepared), **extra}:
            checks = [
                (not extra, f"unexpected plan fields {list(extra)!r}"),
                (payloads == lines, f"prepared stderr {payloads!r} != {lines!r}"),
            ]
            signatures = [_exception_signature(exc) for exc in prepared]
            checks.append((signatures == exceptions, f"prepared exceptions {signatures!r} != {exceptions!r}"))
            match exceptions:
                case []:
                    # The scenario specifies a return value when the host has no exception to raise.
                    checks.append((actual == value, f"plan value {actual!r} != {value!r}"))
            for passed, message in checks:
                failures.extend({True: (), False: (f"{label}: {message}",)}[passed])
        case _:
            failures.append(f"{label}: expected a StartupPlan, got {plan!r}")
    return failures


def probe_run_startup_plan():
    """Check ordered and empty completion across startup actions."""
    try:  # honest: ignore HC-P002: report the missing production route at the probe boundary
        from honest_check.orchestrate import _run_startup
    except ImportError as exc:
        return [f"cannot import _run_startup: {exc}"]

    failures = []
    for label, paths, severity, action, value, lines, exceptions in _CASES:
        failures.extend(
            _check_case(_run_startup, label, _SOURCES, paths, severity, action, value, lines, exceptions)
        )

    return failures
