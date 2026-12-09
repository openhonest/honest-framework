# scenario: build_inventory keeps a change listed twice as two candidates that repeat a located identity
# inherits: hd=python/honest-mutation/honest-mutation.hd::build_inventory -> feature=specs/features/honest-mutation.feature::build_inventory keeps a change listed twice as two candidates that repeat a located identity
"""build_inventory keeps a change listed twice as two candidates that repeat a located identity."""

import honest_parse
from honest_test import mutate_source
from honest_mutation.capture import repeats_located
from honest_mutation.run import build_inventory

UNIT = "honest-x/src/honest_x/a.py"
TEXT = "def f(a):\n    return a < 1\n"


def probe_build_inventory_listed_twice():
    bad = []
    found = [change for change in mutate_source(TEXT) if change["original"] == "<"]
    if not found:
        return ["the published generator gave no change of <"]
    change = found[0]
    source = {"unit": UNIT, "fqmn": "honest_x.a", "path": "/root/" + UNIT, "text": TEXT}
    start = TEXT.encode().index(b"<")
    expect = (UNIT, change["change_kind"], change["location"], "<", change["replacement"], {"start_byte": start, "end_byte": start + 1})
    for times, repeated in ((1, False), (2, True)):
        parsed = {"changes": {UNIT: [change] * times}, "trees": {UNIT: honest_parse.parse(TEXT.encode(), "python")}, "unparsed": []}
        got = build_inventory([source], parsed)["candidates"]
        seen = [tuple(c[k] for k in ("unit", "change_kind", "location", "original", "replacement", "span")) for c in got]
        if seen != [expect] * times:
            bad.append(f"listed {times}: candidates {seen}, expected {[expect] * times}")
        if repeats_located(got) is not repeated:
            bad.append(f"listed {times}: repeats_located {repeats_located(got)}, expected {repeated}")
    return bad
