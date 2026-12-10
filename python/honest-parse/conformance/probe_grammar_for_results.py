# scenario: grammar_for carries an empty results list in its fault
# inherits: hd=python/honest-parse/honest-parse.hd::grammar_for -> feature=specs/features/honest-parse.feature::grammar_for carries an empty results list in its fault -> test=python/honest-parse/conformance/probe_grammar_for_results.py::probe_grammar_for_results
from honest_parse import parse

def _wrong(label, got, code, category):
    checks = (
        ("six fields", isinstance(got, dict) and set(got) == {"is_err", "code", "message", "category", "results", "detail"}),
        ("code", isinstance(got, dict) and got.get("code") == code),
        ("category", isinstance(got, dict) and got.get("category") == category),
        ("results", isinstance(got, dict) and got.get("results") == []),
    )
    return [f"{label}: {name}" for name, held in checks if not held]


def probe_grammar_for_results():
    got = parse(b"x", "no-such")
    envelope = [] if set(got) == {"err"} else ["grammar_for: envelope"]
    return envelope + _wrong("grammar_for", got.get("err"), "unknown_grammar", "server")
