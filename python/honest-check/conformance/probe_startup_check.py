# scenario: startup_check
# inherits: hd=python/honest-check/honest-check.hd::startup_check -> feature=specs/features/honest-check.feature::startup_check
"""Exercise completed startup analysis over real Python files."""

import contextlib
import io
import tempfile
from pathlib import Path


_CHAIN = {
    "rule_id": "HC007",
    "severity": "error",
    "message": "empty chain: chain() constructed with no links",
    "source_location": "chain.py:1:5",
    "context": "p = chain(links=[])",
    "fixable": False,
}
_RECOVERED = {
    "rule_id": "HC-SYN",
    "severity": "error",
    "message": "source does not parse",
    "source_location": "broken.py",
    "context": "",
    "fixable": False,
}
_CHAIN_MESSAGE = "chain.py:1:5: error HC007: empty chain: chain() constructed with no links"
_RECOVERED_MESSAGE = "broken.py: error HC-SYN: source does not parse"
_CASES = (
    (("chain.py",), "warn", {"return": [_CHAIN], "stderr": _CHAIN_MESSAGE + "\n"}),
    (("chain.py",), "raise", {"raise": (_CHAIN_MESSAGE,), "parse_failure": False, "stderr": ""}),
    (("chain.py",), "halt", {"exit": (int, 1), "stderr": _CHAIN_MESSAGE + "\n"}),
    (("broken.py",), "warn", {"return": [_RECOVERED], "stderr": _RECOVERED_MESSAGE + "\n"}),
    (("broken.py",), "raise", {"raise": (_RECOVERED_MESSAGE,), "parse_failure": False, "stderr": ""}),
    (("broken.py",), "halt", {"exit": (int, 1), "stderr": _RECOVERED_MESSAGE + "\n"}),
    (("clean.py",), "halt", {"return": []}),
    (("machine.py",), "halt", {"return": []}),
)


_MIXED_SOURCES = {
    "clean.py": b"answer = 42\n",
    "broken.py": b"p = chain(links=[])\nbroken =\n",
    "info.py": b'v = vocabulary({"a": {1}, "b": lambda x: x == 1})\n',
}
_INFO = {
    "rule_id": "HC011",
    "severity": "info",
    "message": "predicate recognizer cannot be sampled statically; see the runtime check",
    "source_location": "info.py:1:5",
    "context": 'v = vocabulary({"a": {1}, "b": lambda x: x == 1})',
    "fixable": False,
}
_FULL_MESSAGE = (
    _RECOVERED_MESSAGE + "\n"
    "info.py:1:5: info HC011: predicate recognizer cannot be sampled statically; see the runtime check"
)
_MIXED_PATHS = ("clean.py", "broken.py", "info.py")
_MIXED_CASES = (
    (_MIXED_PATHS, "warn", {"return": [_RECOVERED, _INFO], "stdout": "", "stderr": _RECOVERED_MESSAGE + "\n"}),
    (_MIXED_PATHS, "raise", {
        "raise": (_FULL_MESSAGE,), "message": _FULL_MESSAGE, "parse_failure": False,
        "stdout": "", "stderr": "",
    }),
    (_MIXED_PATHS, "halt", {"exit": (int, 1), "stdout": "", "stderr": _RECOVERED_MESSAGE + "\n"}),
    (("clean.py",), "raise", {"return": [], "stdout": "", "stderr": ""}),
)


def probe_startup_check():
    """Report differences in findings, startup exceptions, exits, and output."""
    try:
        from honest_check import HonestCheckError, startup_check
    except ImportError as exc:
        return [f"cannot import startup_check and HonestCheckError: {exc}"]

    legacy_sources = {
        "chain.py": b"p = chain(links=[])\n",
        "broken.py": b"def broken(  :::\n",
        "clean.py": b"answer = 42\n",
        "machine.py": (
            b'machine = state_machine(states=vocabulary({"state": {"a", "b"}}), '
            b'events=vocabulary({"event": {"go"}}), initial="a", '
            b'transitions={("a", "go"): "a"})\n'
        ),
    }
    bad = []
    for sources, cases in ((legacy_sources, _CASES), (_MIXED_SOURCES, _MIXED_CASES)):
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            Path("honest-check.toml").write_bytes(b"[rules]\n")
            for path, source in sources.items():
                Path(path).write_bytes(source)

            for paths, action, expected in cases:
                stdout = io.StringIO()
                stderr = io.StringIO()
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    try:
                        observed = {"return": startup_check(list(paths), action, "error")}
                    except HonestCheckError as exc:
                        observed = {"raise": exc.args, "parse_failure": hasattr(exc, "parse_failure")}
                        if "message" in expected:
                            observed["message"] = str(exc)
                    except SystemExit as exc:
                        observed = {"exit": (type(exc.code), exc.code)}
                    except Exception as exc:
                        observed = {"unexpected exception": (type(exc).__name__, exc.args)}

                if "stdout" in expected:
                    observed["stdout"] = stdout.getvalue()
                if "stderr" in expected:
                    observed["stderr"] = stderr.getvalue()
                for field in sorted(expected.keys() | observed.keys()):
                    actual_value = observed.get(field, "<absent>")
                    expected_value = expected.get(field, "<absent>")
                    if actual_value != expected_value or field not in expected or field not in observed:
                        bad.append(
                            f"{', '.join(paths)} {action} {field}: "
                            f"got {actual_value!r}, expected {expected_value!r}"
                        )

    return bad
