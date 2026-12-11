# scenario: Checker source routes stop on the original provider failure
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration_from_sources -> feature=specs/features/honest-check.feature::Checker source routes stop on the original provider failure
from unittest.mock import patch

from honest_check import crossing
from honest_parse import parse


def probe_source_route_progress():
    first = {"path": "first.py", "text": b"def first(): pass\n"}
    second = {"path": "second.py", "text": b"def second(): pass\n"}
    export = b"__all__ = ['first']\n"
    sources = [first, second]
    fault = parse(b"", "fixture-unknown")
    cases = (
        (crossing.cross_declaration_from_sources, (sources, {}, b"", []), first["text"]),
        (crossing.cross_declaration_from_sources, ([], {}, export, []), export),
        (crossing.exported_exception_names_from_sources, (sources, export), export),
        (crossing.check_references_from_sources, (sources, None), first["text"]),
        (crossing.check_roles_from_sources, (sources, None), first["text"]),
        (crossing.check_auth_from_sources, (sources,), first["text"]),
    )
    failures = []
    for route, args, parsed in cases:
        with patch.object(crossing, "read_parsed_tree", return_value=fault) as provider:
            actual = route(*args)
        if actual is not fault or provider.call_count != 1 or provider.call_args.args[0] != parsed:
            failures.append(f"{route.__name__}: result {actual!r}, provider calls {provider.call_args_list!r}")
    return failures
