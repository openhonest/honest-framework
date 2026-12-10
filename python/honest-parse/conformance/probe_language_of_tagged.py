# scenario: language_of an unplaceable extension answers a tagged fault inside the err envelope
# inherits: hd=python/honest-parse/honest-parse-language.hd::language_of -> feature=specs/features/honest-parse.feature::language_of an unplaceable extension answers a tagged fault inside the err envelope
from honest_parse import language_of, parse_source, place_source

_CALLS = (
    ("language_of", lambda: language_of("a.cobol")),
    ("place_source", lambda: place_source(b"x", "a.cobol")),
    ("parse_source", lambda: parse_source(b"x", "a.cobol")),
)


def _failures(name, result):
    checks = (
        ("envelope", set(result) == {"err"}),
        ("code", result["err"]["code"] == "unplaceable_extension"),
        ("tag", result["err"].get("is_err") is True),
    )
    return [f"{name}: {label}" for label, _ in filter(lambda check: not check[1], checks)]


def probe_language_of_tagged():
    placed = [f"ok arm changed: {item!r}" for item in filter(lambda item: item != {"ok": "python"}, [language_of("a.py")])]
    return placed + [failure for name, call in _CALLS for failure in _failures(name, call())]
