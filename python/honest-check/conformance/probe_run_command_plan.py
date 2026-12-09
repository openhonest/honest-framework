# scenario: _run_command writes the ordinary report and returns the completed recipient plan
# inherits: hd=python/honest-check/honest-check-command.hd::_run_command -> feature=specs/features/honest-check.feature::_run_command writes the ordinary report and returns the completed recipient plan
# scenario: _run_command executes the prepared stderr write for failed declaration admission
# inherits: hd=python/honest-check/honest-check-command.hd::_run_command -> feature=specs/features/honest-check.feature::_run_command executes the prepared stderr write for failed declaration admission
"""Check command plans and their writes using reachable argv and real files."""

from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from itertools import compress
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check.errors import HonestCheckError

_ADOPTION = "honest-check: adoption level Declared — 58 of 58 rules enforced.\n"
_CLEAN = _ADOPTION + "Found 0 errors, 0 warnings.\n"
_BROKEN = b"p = chain(links=[])\nbroken =\n"
_DECLARATION = "missing declarations/./absent.hd"
_FAULT = {
    "problem": "the --declaration path missing declarations/./absent.hd names no file",
    "remedy": "correct the --declaration path, or fix the declaration so honest-design can parse it",
}
_MESSAGE = _FAULT["problem"] + " — " + _FAULT["remedy"]
_RECIPIENTS = ("direct", "python", "shell")
_REPORTS = (
    ("clean.py", [], "0", _CLEAN),
    ("empty", [], "0", _CLEAN),
    (
        "broken.py", [], "1",
        _ADOPTION + "broken.py: error HC-SYN\nsource does not parse\n\nFound 1 errors, 0 warnings.\n",
    ),
    ("broken.py", ["--report"], "0", _ADOPTION + "HC-SYN: 1\nFound 1 errors, 0 warnings.\n"),
)


def _observe(command, argv, recipient):
    stdout, stderr = StringIO(), StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        try:  # honest: ignore HC-P002: report an escaped exception at the probe boundary
            plan = command(argv, recipient)
        except (Exception, SystemExit) as exc:
            return exc, stdout.getvalue(), stderr.getvalue()
    return plan, stdout.getvalue(), stderr.getvalue()


def _exception_signature(exception):
    match exception:
        case SystemExit():
            return exception.__class__, exception.code.__class__, exception.code
        case HonestCheckError():
            return exception.__class__, exception.args, hasattr(exception, "parse_failure")
        case _:
            return exception.__class__,


def _check(command, argv, recipient, value, lines, exceptions, stdout):
    label = f"{recipient} {argv!r}"
    plan, actual_out, actual_err = _observe(command, argv, recipient)
    match plan:
        case BaseException():
            return [f"{label}: raised {plan.__class__.__name__}{plan.args!r}"]
        case {"value": actual_value, "stderr_lines": list(payloads), "exceptions": list(prepared), **extra}:
            signatures = list(map(_exception_signature, prepared))
        case _:
            return [f"{label}: expected CliTerminalPlan, got {plan!r}"]

    expected_err = "".join(line + "\n" for line in lines)
    checks = (
        ("extra plan fields", extra, {}),
        ("value", (actual_value.__class__, actual_value), (value.__class__, value)),
        ("prepared stderr", payloads, lines),
        ("prepared exceptions", signatures, exceptions),
        ("stdout", actual_out, stdout),
        ("stderr", actual_err, expected_err),
    )
    messages = (f"{label}: {field} {actual!r} != {expected!r}" for field, actual, expected in checks)
    return list(compress(messages, (actual != expected for _, actual, expected in checks)))


def probe_run_command_plan():
    """Check ordinary completion and failed admission for each CLI recipient."""
    try:  # honest: ignore HC-P002: report a missing production route at the probe boundary
        from honest_check.orchestrate import _run_command
    except ImportError as exc:
        return [f"cannot import _run_command: {exc}"]

    failures = []
    for path, options, code, stdout in _REPORTS:
        for recipient in _RECIPIENTS:
            with TemporaryDirectory() as directory, chdir(directory):
                Path("empty").mkdir()
                Path("honest-check.toml").write_bytes(b'[check]\nadoption = "Declared"\n')
                Path("clean.py").write_bytes(b"answer = 42\n")
                Path("broken.py").write_bytes(_BROKEN)
                argv = [path, "--rule", "HC-SYN", *options]
                value = {"direct": code, "python": code, "shell": int(code)}[recipient]
                failures.extend(_check(_run_command, argv, recipient, value, [], [], stdout))

    admission = (
        ("direct", _FAULT, [], []),
        ("python", None, [], [(HonestCheckError, (_MESSAGE,), False)]),
        ("shell", None, [_MESSAGE], [(SystemExit, int, 2)]),
    )
    for options in ([], ["--report"]):
        for recipient, value, lines, exceptions in admission:
            with TemporaryDirectory() as directory, chdir(directory):
                Path("broken.py").write_bytes(_BROKEN)
                argv = ["broken.py", "--declaration", _DECLARATION, "--rule", "HC-SYN", *options]
                failures.extend(_check(_run_command, argv, recipient, value, lines, exceptions, ""))

    return failures
