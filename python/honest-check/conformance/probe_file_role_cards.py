# scenario: _file_role_cards preserves sibling and base root attribution
# inherits: hd=python/honest-check/honest-check-command.hd::_file_role_cards -> feature=specs/features/honest-check.feature::_file_role_cards preserves sibling and base root attribution
"""Use exact definition metadata to select each root from the proper declaration."""

from honest_check.context import build_context
from honest_check.orchestrate import _check_each_file, _file_role_cards
from honest_check.rules import check_source


def probe_file_role_cards():
    ctx = build_context(b"def base(): pass\ndef job(): pass\n", "src/work.py", {})
    base = {"name": "base", "role": "fn"}
    job = {"name": "job", "role": "reader"}
    source = "src/work.py"
    row = {"source": source, "definition": "job", "owner": "part.hd::job"}
    evidence = {
        "source_path": source,
        "primary": {"name": "base", "functions": [base, job]},
        "siblings": {"part.hd": {"name": "part", "functions": [job]}},
        "metadata": {"tool": {"honest-check": {"role-owners": [row]}}},
    }
    expected = {0: ("base", base), 17: ("part", job)}
    actual = _file_role_cards(ctx, evidence)
    failures = [] if actual == expected else [f"role cards: expected {expected!r}, got {actual!r}"]
    other = build_context(b"function demo() { return 1; }", "src/work.js", {})
    if _check_each_file([{"context": other, "declaration": evidence}]) != check_source(other, evidence["primary"]):
        failures.append("non-Python split evidence should use the primary declaration")
    return failures
