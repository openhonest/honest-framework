# scenario: _syntax_error carries an empty results list in its fault
# inherits: hd=python/honest-parse/honest-parse.hd::_syntax_error -> feature=specs/features/honest-parse.feature::_syntax_error carries an empty results list in its fault -> test=python/honest-parse/conformance/probe_syntax_error_results.py::probe_syntax_error_results
from honest_parse import parse_source

def _wrong(label, got, code, category):
    checks = (
        ("six fields", isinstance(got, dict) and set(got) == {"is_err", "code", "message", "category", "results", "detail"}),
        ("code", isinstance(got, dict) and got.get("code") == code),
        ("category", isinstance(got, dict) and got.get("category") == category),
        ("results", isinstance(got, dict) and got.get("results") == []),
    )
    return [f"{label}: {name}" for name, held in checks if not held]


def probe_syntax_error_results():
    got = parse_source(b"def f(:\n", "a.py")
    envelope = [] if set(got) == {"err"} else ["_syntax_error: envelope"]
    return envelope + _wrong("_syntax_error", got.get("err"), "syntax_error", "client")
