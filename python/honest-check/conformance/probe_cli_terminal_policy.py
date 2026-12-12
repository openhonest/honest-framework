# scenario: cli_terminal_policy prepares completed codes for each recipient
# inherits: hd=python/honest-check/honest-check-command.hd::cli_terminal_policy -> feature=specs/features/honest-check.feature::cli_terminal_policy prepares completed codes for each recipient
# scenario: cli_terminal_policy prepares a declaration admission fault for each recipient
# inherits: hd=python/honest-check/honest-check-command.hd::cli_terminal_policy -> feature=specs/features/honest-check.feature::cli_terminal_policy prepares a declaration admission fault for each recipient
# scenario: cli_terminal_policy prepares the original no-tree failure for each recipient
# inherits: hd=python/honest-check/honest-check-command.hd::cli_terminal_policy -> feature=specs/features/honest-check.feature::cli_terminal_policy prepares the original no-tree failure for each recipient

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from itertools import compress

from honest_check.errors import HonestCheckError
from honest_check.orchestrate import cli_terminal_policy
from honest_parse import parse


def _plan_failures(plan, result, outcome, recipient, message, expected_code):
    match plan:
        case {"value": value, "stderr_lines": lines, "exceptions": exceptions, **extra}:
            pass
        case _:
            return ["expected exactly value, stderr_lines, and exceptions"]

    match (outcome, recipient):
        case ("admission" | "no-tree", "shell"):
            expected_lines = [message]
        case _:
            expected_lines = []
    failures = list(compress(
        ("expected exactly value, stderr_lines, and exceptions", f"expected stderr_lines == {expected_lines!r}"),
        (bool(extra), lines != expected_lines),
    ))

    match (outcome, recipient):
        case ("completed", _):
            failures.extend(compress(
                (f"expected completed value {expected_code!r} with exact type",),
                (value.__class__ is not expected_code.__class__ or value != expected_code,),
            ))
        case ("admission", "direct"):
            failures.extend(compress(
                ("expected the original admission fault as value",), (value is not result,),
            ))
        case ("no-tree", "direct"):
            match value:
                case {"message": observed, "parse_failure": envelope, **extra_value}:
                    exact = observed == message and envelope is result and not extra_value
                case _:
                    exact = False
            failures.extend(compress(
                ("expected the exact disposition with the original parser envelope",), (not exact,),
            ))
        case _:
            failures.extend(compress(("expected an absent value",), (value is not None,)))

    match (outcome, recipient, exceptions):
        case ("completed", _, list([])) | (_, "direct", list([])):
            pass
        case ("completed", _, _) | (_, "direct", _):
            failures.append("expected an empty list of exceptions")
        case (_, "python", list([HonestCheckError() as error])):
            failures.extend(compress(
                ("expected exactly HonestCheckError", "expected the exact diagnostic as the sole exception argument"),
                (error.__class__ is not HonestCheckError, error.args != (message,)),
            ))
            match outcome:
                case "admission":
                    failures.extend(compress(
                        ("expected no parse_failure attribute on the admission error",),
                        (hasattr(error, "parse_failure"),),
                    ))
                case "no-tree":
                    failures.extend(compress(
                        ("expected the original parser envelope on the exception",),
                        (getattr(error, "parse_failure", None) is not result,),
                    ))
        case (_, "shell", list([SystemExit() as error])):
            failures.extend(compress(
                ("expected exactly SystemExit", "expected integer SystemExit code 2"),
                (error.__class__ is not SystemExit, error.code.__class__ is not int or error.code != 2),
            ))
        case _:
            failures.append(f"expected one prepared exception of the exact type for {recipient}")
    return failures


def probe_cli_terminal_policy() -> list[str]:
    """Exercise each terminal outcome directly with every CLI recipient."""
    problem = "the --declaration path missing declarations/./absent.hd names no file"
    remedy = "correct the --declaration path, or fix the declaration so honest-design can parse it"
    admission_message = f"{problem} — {remedy}"
    parser_message = (
        "no grammar named 'zzz'; honest-parse carries css, elixir, go, hd, html, "
        "javascript, jinja, php, python, ruby"
    )
    expected_fault = {
        "is_err": True,
        "results": [],
        "code": "unknown_grammar",
        "category": "server",
        "detail": {
            "language": "zzz",
            "supported": ["css", "elixir", "go", "hd", "html", "javascript", "jinja", "php", "python", "ruby"],
        },
        "message": parser_message,
    }

    failures = []
    for recipient, codes in (("direct", ("0", "1")), ("python", ("0", "1")), ("shell", (0, 1))):
        parse_failure = parse(b"broken =\n", "zzz")
        match parse_failure == {"err": expected_fault}:
            case False:
                failures.append(f"no-tree/{recipient}: expected exact provider fault, got {parse_failure!r}")
                continue
        cases = (
            (f"completed/{recipient}/0", "completed", "0", "", codes[0]),
            (f"completed/{recipient}/1", "completed", "1", "", codes[1]),
            (f"admission/{recipient}", "admission", {"problem": problem, "remedy": remedy}, admission_message, None),
            (f"no-tree/{recipient}", "no-tree", parse_failure, parser_message, None),
        )
        for label, outcome, result, message, expected_code in cases:
            original = deepcopy(result)
            stdout, stderr = StringIO(), StringIO()
            observations = []
            with redirect_stdout(stdout), redirect_stderr(stderr):
                try:  # honest: ignore HC-P002: observe premature host exceptions at the probe boundary
                    plan = cli_terminal_policy(result=result, recipient=recipient)
                except (Exception, SystemExit) as error:
                    observations.append(f"expected normal return, raised {error.__class__.__name__}")
                else:
                    observations.extend(_plan_failures(plan, result, outcome, recipient, message, expected_code))
            observations.extend(compress(
                ("expected empty stdout", "expected empty stderr", "expected unchanged input"),
                (stdout.getvalue() != "", stderr.getvalue() != "", result != original),
            ))
            failures.extend(f"{label}: {observation}" for observation in observations)
    return failures
