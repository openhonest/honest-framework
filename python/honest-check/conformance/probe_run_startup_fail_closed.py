# scenario: check_paths fails closed on an unplaceable startup path
# inherits: hd=python/honest-check/honest-check.hd::check_paths -> feature=specs/features/honest-check.feature::check_paths fails closed on an unplaceable startup path
"""The startup query fails closed: an unrecognized or extensionless path has its
grammar-selection err routed, never parsed as Python.

This pins the err-arm of _run_startup, reached through the public check_paths
entry. When grammar_for_path answers an err (no silent Python fallback), the arm
keeps that err as the parsed value, advance_parse stops, and the err ParseFailure
is returned to the caller. No HC finding is produced from parsing the bytes as
Python, so the result is never a StartupFindings {"all", "blocking"} record.

A recognized .py path is the positive control: it parses and runs the startup
checks normally, returning the StartupFindings record.
"""

from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check import check_paths

# Bytes that, were they parsed as Python, recover with a syntax error and raise
# an HC-SYN finding (the same shape as the scenario's broken.py). Under fail-closed
# routing they are never parsed as Python, so no finding is produced from them.
_WOULD_BE_PYTHON = b"p = chain(links=[])\nbroken =\n"

_FAIL_CLOSED = "fail-closed"
_CASES = (
    # label, filename, bytes, severity, expected outcome
    ("unrecognized extension", "notes.txt", _WOULD_BE_PYTHON, "error", _FAIL_CLOSED),
    ("extensionless path", "notes", _WOULD_BE_PYTHON, "error", _FAIL_CLOSED),
    ("recognized .py control", "clean.py", b"answer = 42\n", "error", {"all": [], "blocking": []}),
)


def _run(name, severity):
    stdout, stderr = StringIO(), StringIO()
    try:
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = check_paths(paths=[name], severity=severity)
    except Exception as exc:  # a defeated err-arm crashes on the err grammar
        return None, [f"raised {type(exc).__name__}: {exc}"]
    faults = []
    if stdout.getvalue() != "":
        faults.append(f"expected empty stdout, got {stdout.getvalue()!r}")
    if stderr.getvalue() != "":
        faults.append(f"expected empty stderr, got {stderr.getvalue()!r}")
    return result, faults


def probe_run_startup_fail_closed() -> list[str]:
    """An unrecognized or extensionless startup path routes its err ParseFailure and is never parsed as Python; a recognized .py path runs the startup checks normally."""
    failures = []
    with TemporaryDirectory() as directory, chdir(directory):
        Path("honest-check.toml").write_bytes(b"[rules]\n")
        for label, name, body, severity, expect in _CASES:
            Path(name).write_bytes(body)
            result, faults = _run(name, severity)
            failures.extend(f"{label}: {fault}" for fault in faults)
            if result is None:
                continue
            match expect:
                case "fail-closed":
                    routed = (
                        isinstance(result, dict)
                        and "err" in result
                        and "all" not in result
                        and "blocking" not in result
                    )
                    if not routed:
                        failures.append(
                            f"{label}: expected the path routed as an err ParseFailure, "
                            f"never parsed as Python, got {result!r}"
                        )
                        continue
                    if result["err"].get("is_err") is not True:
                        failures.append(
                            f"{label}: expected the err envelope flagged is_err True, "
                            f"got {result['err'].get('is_err')!r}"
                        )
                    if result["err"].get("category") != "client":
                        failures.append(
                            f"{label}: expected the grammar err category 'client', "
                            f"got {result['err'].get('category')!r}"
                        )
                    if result["err"].get("code") != "unplaceable_extension":
                        failures.append(
                            f"{label}: expected the unplaceable_extension grammar err, "
                            f"got code {result['err'].get('code')!r}"
                        )
                    if result["err"].get("detail", {}).get("path") != name:
                        failures.append(
                            f"{label}: expected the routed err to name {name!r}, "
                            f"got detail {result['err'].get('detail')!r}"
                        )
                case _:
                    if result != expect:
                        failures.append(f"{label}: expected {expect}, got {result!r}")
    return failures


if __name__ == "__main__":
    for line in probe_run_startup_fail_closed():
        print(line)
