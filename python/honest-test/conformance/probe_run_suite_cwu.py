# scenario: _vocab_coverage computes coverage for each live vocabulary
# inherits: hd=python/honest-test/honest-test.hd::_vocab_coverage -> feature=specs/features/honest-test.feature::_vocab_coverage computes coverage for each live vocabulary
"""An accepted empty Set has no manifest cases and stays present in coverage."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from probe_cli_host import _run_honest_test


_FIXTURE = """from honest_type import vocabulary

class Alpha: pass
class Beta: pass

empty = vocabulary(dict(action=set()))
populated = vocabulary(dict(action={Alpha.__name__, Beta.__name__}))
product = vocabulary(dict(action=set(), transport={Alpha.__name__, Beta.__name__}))
"""
_EMPTY = {"exercised": 0, "total": 0, "pct": 0}
_TWO = {"exercised": 2, "total": 2, "pct": 100}


def probe_run_suite_cwu():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / "src"
        source.mkdir()
        (source / "cwu_fixture.py").write_text(_FIXTURE, encoding="utf-8")
        result = _run_honest_test(source, root)
        if result.returncode != 0 or result.stderr:
            return [f"Expected a completed run, got {result.returncode}, stderr {result.stderr!r}"]
        lines = dict(line.strip().split(":", 1) for line in result.stdout.splitlines() if ":" in line)
        counts = {name: lines.get(name, "").strip() for name in ("vocabularies found", "permutations run", "failures")}
        expected_counts = {"vocabularies found": "3", "permutations run": "2", "failures": "0"}
        if counts != expected_counts:
            return [f"Expected {expected_counts}, got {counts}"]
        actual = json.loads((root / "coverage.json").read_text(encoding="utf-8"))["vocabularies"]
        expected = {"0": _EMPTY, "1": _TWO, "2": _EMPTY}
        return [] if actual == expected else [f"Expected {expected}, got {actual}"]


def run():
    failures = probe_run_suite_cwu()
    for failure in failures:
        print(f"FAIL probe_run_suite_cwu: {failure}")
    return int(bool(failures))
