# scenario: build_inventory keeps a change whose numeric range is missing as a candidate with no job
# inherits: hd=python/honest-mutation/honest-mutation.hd::build_inventory -> feature=specs/features/honest-mutation.feature::build_inventory keeps a change whose numeric range is missing as a candidate with no job
"""build_inventory keeps a change whose numeric range is missing as a candidate with no job."""

from honest_mutation.run import build_inventory


def SOURCE(name, text):
    return {"unit": f"honest-x/src/honest_x/{name}.py", "fqmn": f"honest_x.{name}", "path": f"/root/honest-x/src/honest_x/{name}.py", "text": text}


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


GOOD = "def f(a):\n    return a < 1\n"
OTHER = "def g(b):\n    return b and True\n"


def probe_build_inventory_unknown_site():
    bad = []
    source = SOURCE("a", GOOD)
    nowhere = {"location": "Point(row=9, column=0)-Point(row=9, column=1)", "change_kind": "constant_replace", "original": "1", "replacement": "0"}
    placed = {"location": "Point(row=1, column=13)-Point(row=1, column=14)", "change_kind": "comparison_swap", "original": "<", "replacement": "<="}
    start = GOOD.encode().index(b"<")
    placed["span"] = {"start_byte": start, "end_byte": start + 1}
    parsed = {"changes": {source["unit"]: [nowhere, placed]}, "unparsed": []}
    got = build_inventory([source], parsed)
    CHECK(bad, "candidates", [(c["location"], c["splice"]) for c in got["candidates"]],
          [(nowhere["location"], {"observation": "unspliced", "cause": "unknown_site"}), (placed["location"], None)])
    CHECK(bad, "job positions", [job["position"] for job in got["jobs"]], [1])
    return bad
