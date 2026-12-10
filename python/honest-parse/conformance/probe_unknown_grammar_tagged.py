# scenario: _unknown_grammar an unknown grammar answers a tagged fault inside the err envelope
# inherits: hd=python/honest-parse/honest-parse.hd::_unknown_grammar -> feature=specs/features/honest-parse.feature::_unknown_grammar an unknown grammar answers a tagged fault inside the err envelope
from honest_parse import grammar_for, parse, parse_root_node, read_by_language

_CALLS = (
    ("grammar_for", lambda: grammar_for("cobol")),
    ("parse", lambda: parse(b"x", "cobol")),
    ("parse_root_node", lambda: parse_root_node(b"x", "cobol")),
    ("read_by_language", lambda: read_by_language(b"x", "cobol")),
)


def _failures(name, result):
    checks = (
        ("envelope", set(result) == {"err"}),
        ("code", result["err"]["code"] == "unknown_grammar"),
        ("tag", result["err"].get("is_err") is True),
    )
    return [f"{name}: {label}" for label, _ in filter(lambda check: not check[1], checks)]


def probe_unknown_grammar_tagged():
    return [failure for name, call in _CALLS for failure in _failures(name, call())]
