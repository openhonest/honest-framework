# scenario: main
# inherits: hd=python/honest-check/honest-check-command.hd::main -> feature=specs/features/honest-check.feature::main
"""Check the Python command's completed string status and declaration fault."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from honest_check import main
from honest_check.errors import HonestCheckError


_CLEAN = "def choose(flag):\n    return 1\n"
_BAD_IF = "def choose(flag):\n    if flag:\n        return 1\n    return 0\n"
_CASES = (
    ("clean tree", "clean.py", _CLEAN, "0"),
    ("tree with `if`", "bad.py", _BAD_IF, "1"),
)


def probe_main():
    """Check the completed string codes and the silent missing-declaration fault."""
    comparisons = []
    for label, filename, source, expected in _CASES:
        with TemporaryDirectory() as directory:
            (Path(directory) / filename).write_text(source, encoding="utf-8")
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                observed = main([directory])
        comparisons.append(
            (observed == expected, f"main [{label}] got {observed!r}, expected {expected!r}")
        )

    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "clean.py").write_text(_CLEAN, encoding="utf-8")
        argv = [directory, "--declaration", str(root / "nope.hd")]
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            with TestCase().assertRaises(HonestCheckError) as raised:
                main(argv)

    exception_class = raised.exception.__class__
    comparisons.extend(
        (
            (
                exception_class is HonestCheckError,
                f"main [missing declaration] raised {exception_class!r}, expected {HonestCheckError!r}",
            ),
            (stdout.getvalue() == "", "main [missing declaration] wrote to stdout"),
            (stderr.getvalue() == "", "main [missing declaration] wrote to stderr"),
        )
    )
    return [message for _, message in filter(lambda comparison: not comparison[0], comparisons)]
