# scenario: parse_compare_args refuses an argv too short to name two paths
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_compare_args -> feature=specs/features/honest-mutation.feature::parse_compare_args refuses an argv too short to name two paths -> test=python/honest-mutation/conformance/probe_parse_compare_args_too_short.py::probe_parse_compare_args_too_short
"""parse_compare_args refuses an argv too short to name two paths."""

from honest_mutation.report import parse_compare_args


def probe_parse_compare_args_too_short():
    bad = []
    for argv in ([], ["compare"]):
        got = parse_compare_args(argv)
        seen = (got["earlier"], got["later"], (got["fault"] or {}).get("problem"))
        if seen != (None, None, "bad_arguments"):
            bad.append(f"{argv!r}: got {got!r}")
    return bad
