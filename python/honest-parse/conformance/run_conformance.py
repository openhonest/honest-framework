"""honest-parse conformance runner.

Each case is data. Two kinds:
  - error: {source, expect_error} - parse the source and check whether the tree carries a
    syntax error (first_error_node), against the expectation.
  - text:  {source, expect_root_text} - the root node's text must span the whole source.
The runner parses and checks; no per-case hand-coded tests.

  uv run --package honest-parse python honest-parse/conformance/run_conformance.py
"""

import importlib
import json
import sys
from pathlib import Path

from honest_parse import first_error_node, parse


def _check_error(case):
    root = parse(case["source"].encode("utf-8"), case.get("language", "python")).root_node
    has_error = first_error_node(root) is not None
    return has_error == case["expect_error"], f"error={has_error}"


def _check_text(case):
    source = case["source"].encode("utf-8")
    root = parse(source, case.get("language", "python")).root_node
    text = root.text.decode("utf-8", "replace")
    return text == case["expect_root_text"], f"got {text!r}"


_CHECKERS = {"error": _check_error, "text": _check_text}


def _kind(case):
    return "text" if "expect_root_text" in case else "error"


def run(suite_path):
    suite = json.loads(Path(suite_path).read_text(encoding="utf-8"))
    passed = 0
    failed = 0
    for case in suite["cases"]:
        ok, detail = _CHECKERS[_kind(case)](case)
        if ok:
            passed += 1
        else:
            failed += 1
            print(f"FAIL {case['id']} [{_kind(case)}]: {detail}")
    print(f"conformance: {passed} passed, {failed} failed, {passed + failed} total")
    return 0 if failed == 0 else 1


_PROBES = (
    "probe_node_text",
    "probe_unknown_grammar_tagged",
    "probe_language_of_tagged",
    "probe_syntax_error_tagged",
    "probe_grammar_for_results",
    "probe_language_of_results",
    "probe_syntax_error_results",
)


def run_probes():
    failed = 0
    for name in _PROBES:
        try:
            failures = getattr(importlib.import_module(name), name)()
        except Exception as exc:  # a probe that raises fails itself and the rest still run
            failures = [f"raised {type(exc).__name__}: {exc}"]
        failed += bool(failures)
        for failure in failures:
            print(f"FAIL {name}: {failure}")
    print(f"probes: {len(_PROBES) - failed} passed, {failed} failed, {len(_PROBES)} total")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    import laws_parse

    default = str(Path(__file__).parent / "suite.json")
    suite_status = run(sys.argv[1] if len(sys.argv) > 1 else default)
    laws_status = laws_parse.run()
    probe_status = run_probes()
    raise SystemExit(suite_status or laws_status or probe_status)
