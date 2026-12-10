# scenario: _syntax_error a syntax error answers a tagged fault inside the err envelope
# inherits: hd=python/honest-parse/honest-parse.hd::_syntax_error -> feature=specs/features/honest-parse.feature::_syntax_error a syntax error answers a tagged fault inside the err envelope
from honest_parse import parse_source, place_source

_CALLS = (("place_source", place_source), ("parse_source", parse_source))


def _failures(name, call):
    broken = call(b"def f(:\n", "a.py")
    checks = (
        ("envelope", set(broken) == {"err"}),
        ("code", broken["err"]["code"] == "syntax_error"),
        ("tag", broken["err"].get("is_err") is True),
        ("clean envelope", set(call(b"x = 1\n", "a.py")) == {"ok"}),
    )
    return [f"{name}: {label}" for label, _ in filter(lambda check: not check[1], checks)]


def probe_syntax_error_tagged():
    return [failure for name, call in _CALLS for failure in _failures(name, call)]
