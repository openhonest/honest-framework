# scenario: language_of carries an empty results list in its fault
# inherits: hd=python/honest-parse/honest-parse-language.hd::language_of -> feature=specs/features/honest-parse.feature::language_of carries an empty results list in its fault -> test=python/honest-parse/conformance/probe_language_of_results.py::probe_language_of_results
from honest_parse import parse_source

def _wrong(label, got, code, category):
    checks = (
        ("six fields", isinstance(got, dict) and set(got) == {"is_err", "code", "message", "category", "results", "detail"}),
        ("code", isinstance(got, dict) and got.get("code") == code),
        ("category", isinstance(got, dict) and got.get("category") == category),
        ("results", isinstance(got, dict) and got.get("results") == []),
    )
    return [f"{label}: {name}" for name, held in checks if not held]


def probe_language_of_results():
    got = parse_source(b"x", "a.nope")
    envelope = [] if set(got) == {"err"} else ["language_of: envelope"]
    return envelope + _wrong("language_of", got.get("err"), "unplaceable_extension", "client")
