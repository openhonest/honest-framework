# scenario: build_capture passes the laws to the capture
# inherits: hd=python/honest-mutation/honest-mutation.hd::build_capture -> feature=specs/features/honest-mutation.feature::build_capture passes the laws to the capture -> test=python/honest-mutation/conformance/probe_build_capture_passes_the_laws.py::probe_build_capture_passes_the_laws
"""build_capture passes the laws to the capture."""

import honest_mutation.run as unit
import honest_mutation.schedule_results as results
from _support import canonical, check

CANDIDATES = [{"unit": "honest-x/src/honest_x/a.py", "change_kind": "kind_a", "location": f"loc-{n}", "original": "aa", "replacement": "bb", "label": "same", "span": {"start_byte": n, "end_byte": n + 1}, "splice": None} for n in range(3)]
INVENTORY = {"candidates": CANDIDATES, "unparsed": ["b.py"]}
OUTCOMES = {0: {"observation": "caught", "cause": None}, 1: {"observation": "caught", "cause": None}, 2: {"observation": "survived", "cause": None}}
BASELINE = {"observation": "survived", "cause": None}


def probe_build_capture_passes_the_laws():
    bad = canonical()
    laws = {1: "law_b", 2: "law_c"}
    got = unit.build_capture(INVENTORY, OUTCOMES, laws, BASELINE, 1, None)
    check(bad, "law of each change", [change["law"] for change in got["changes"]], [None, "law_b", None])
    check(bad, "baseline, gate status, stop and unparsed", (got["baseline"], got["gate_status"], got["stopped"], got["unparsed"]), ("passed", 1, None, ["b.py"]))
    seen = []
    real = results.capture_run
    results.capture_run = lambda *args: seen.append(args) or real(*args)
    try:
        unit.build_capture(INVENTORY, OUTCOMES, laws, BASELINE, 1, None)
    finally:
        results.capture_run = real
    check(bad, "capture_run was called once", len(seen), 1)
    check(bad, "capture_run received the laws object unchanged", seen[0][3] is laws if seen else None, True)
    check(bad, "laws handed in are unchanged", laws, {1: "law_b", 2: "law_c"})
    return bad
