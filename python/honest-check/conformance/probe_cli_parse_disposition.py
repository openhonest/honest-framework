# scenario: cli_parse_disposition preserves the parser message and failure
# inherits: hd=python/honest-check/honest-check-command.hd::cli_parse_disposition -> feature=specs/features/honest-check.feature::cli_parse_disposition preserves the parser message and failure

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from itertools import compress

from honest_check.orchestrate import cli_parse_disposition
from honest_parse import parse


_CASES = [
    {
        "source": b"broken =\n",
        "language": "zzz",
        "code": "unknown_grammar",
        "output": "",
    },
]


def probe_cli_parse_disposition() -> list[str]:
    """Return the parser message and original failure without reporting, raising or exiting."""
    failures = []
    for case in _CASES:
        parse_failure = parse(case["source"], case["language"])
        expected_failure = deepcopy(parse_failure)
        expected_fault = expected_failure["err"]
        stdout = StringIO()
        stderr = StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            disposition = cli_parse_disposition(parse_failure=parse_failure)

        messages = (
            "fixture did not produce the unknown_grammar parser failure",
            "cli_parse_disposition changed the parser message",
            "cli_parse_disposition did not return the original parser failure",
            "cli_parse_disposition mutated the original parser failure",
            "cli_parse_disposition wrote to stdout",
            "cli_parse_disposition wrote to stderr",
        )
        mismatches = (
            expected_fault["code"] != case["code"],
            disposition.get("message") != expected_fault["message"],
            disposition.get("parse_failure") is not parse_failure,
            parse_failure != expected_failure,
            stdout.getvalue() != case["output"],
            stderr.getvalue() != case["output"],
        )
        failures.extend(compress(messages, mismatches))
    return failures
