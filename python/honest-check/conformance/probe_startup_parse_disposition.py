# scenario: startup_terminal_policy prepares each action for an unknown grammar
# inherits: hd=python/honest-check/honest-check.hd::startup_terminal_policy -> feature=specs/features/honest-check.feature::startup_terminal_policy prepares each action for an unknown grammar

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from itertools import compress

from honest_check.errors import HonestCheckError
from honest_check.orchestrate import startup_terminal_policy
from honest_parse import parse


_CASES = (
    (None, True, False, None),
    ("warn", True, True, None),
    ("raise", False, False, HonestCheckError),
    ("halt", False, True, SystemExit),
    ("continue", False, False, None),
)


def probe_startup_parse_disposition() -> list[str]:
    """Prepare the exact terminal plan without consuming the provider failure."""
    supported = ["css", "elixir", "go", "hd", "html", "javascript", "jinja", "php", "python", "ruby"]
    failures = []
    for action, returns_failure, writes_message, exception_type in _CASES:
        parse_failure = parse(b"broken =\n", "zzz")
        match parse_failure:
            case {"err": {"code": "unknown_grammar", "detail": {"language": "zzz", **extra_detail}, "message": str() as message}}:
                original = deepcopy(parse_failure)
                failures.extend(compress(
                    ("expected exact parser failure detail for zzz",),
                    (extra_detail != {"supported": supported},),
                ))
            case _:
                return [f"expected the provider's unknown_grammar failure for zzz, got {parse_failure!r}"]

        stdout = StringIO()
        stderr = StringIO()
        plan = None
        with redirect_stdout(stdout), redirect_stderr(stderr):
            try:  # honest: ignore HC-P002: capture premature host effects at the probe boundary
                plan = startup_terminal_policy(result=parse_failure, on_error=action)
            except (Exception, SystemExit) as error:
                failures.append(f"{action!r}: expected normal return, raised {error.__class__.__name__}")

        failures.extend(compress(
            (
                f"{action!r}: expected unchanged parser failure fields",
                f"{action!r}: expected empty stdout",
                f"{action!r}: expected empty stderr",
            ),
            (parse_failure != original, stdout.getvalue() != "", stderr.getvalue() != ""),
        ))
        match plan:
            case {"value": value, "stderr_lines": stderr_lines, "exceptions": exceptions, **extra}:
                pass
            case _:
                failures.append(f"{action!r}: expected exactly value, stderr_lines, and exceptions")
                continue

        expected_value = {True: parse_failure, False: None}[returns_failure]
        expected_lines = {True: [message], False: []}[writes_message]
        expected_count = {True: 0, False: 1}[exception_type is None]
        value_description = {True: "the original parser failure", False: "an absent value"}[returns_failure]
        failures.extend(compress(
            (
                f"{action!r}: expected exactly value, stderr_lines, and exceptions",
                f"{action!r}: expected {value_description}",
                f"{action!r}: expected stderr_lines == {expected_lines!r}",
            ),
            (bool(extra), value is not expected_value, stderr_lines != expected_lines),
        ))
        match (exceptions, expected_count):
            case (list([]), 0):
                continue
            case (list([error]), 1):
                pass
            case _:
                failures.append(f"{action!r}: expected a list of {expected_count} prepared exceptions")
                continue

        match error.__class__ is exception_type:
            case False:
                failures.append(f"{action!r}: expected prepared {exception_type.__name__}")
                continue

        match action:
            case "raise":
                failures.extend(compress(
                    (
                        "'raise': expected the provider message as the sole argument",
                        "'raise': expected the original parser failure on the prepared exception",
                    ),
                    (error.args != (message,), getattr(error, "parse_failure", None) is not parse_failure),
                ))
            case "halt":
                code = error.code
                failures.extend(compress(
                    ("'halt': expected integer SystemExit code 1",),
                    ((code.__class__, code) != (int, 1),),
                ))
    return failures
