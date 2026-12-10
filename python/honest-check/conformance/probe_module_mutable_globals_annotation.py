# scenario: module_mutable_globals skips a bare annotation and checks a later assignment normally
# inherits: hd=python/honest-check/honest-check.hd::module_mutable_globals -> feature=specs/features/honest-check.feature::module_mutable_globals skips a bare annotation and checks a later assignment normally
"""Check the module annotation cases through the parser and rule engine."""

from honest_check import build_context, check_source, module_mutable_globals


def probe_module_mutable_globals_annotation():
    cases = (
        ("items: list[int]", set()),
        ("items: list[int] = []", {"items"}),
        ("items: tuple = ()", set()),
        ("items: list[int]\nitems = []", {"items"}),
    )
    failures = []
    for declaration, expected in cases:
        source = f"from honest_type import link\n{declaration}\n@link\ndef read():\n    return items\n"
        context = build_context(source.encode(), "annotation.py", {})
        observed = module_mutable_globals(context)
        warnings = [item for item in check_source(context, None) if item["rule_id"] == "HC008"]
        if observed != expected or len(warnings) != int(bool(expected)):
            failures.append(f"{declaration!r}: expected mutable globals {expected!r}, got {observed!r} and HC008 {warnings!r}")
    return failures
