# scenario: build_inventory keeps every generated change and makes jobs for those that can run
# inherits: hd=python/honest-mutation/honest-mutation.hd::build_inventory -> feature=specs/features/honest-mutation.feature::build_inventory keeps every generated change and makes jobs for those that can run
"""build_inventory keeps every generated change and makes jobs for those that can run."""

from honest_mutation.run import build_inventory


def SOURCE(name, text):
    return {"unit": f"honest-x/src/honest_x/{name}.py", "fqmn": f"honest_x.{name}", "path": f"/root/honest-x/src/honest_x/{name}.py", "text": text}


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


GOOD = "def f(a):\n    return a < 1\n"
OTHER = "def g(b):\n    return b and True\n"


def probe_build_inventory_every_change():
    bad = []
    first = SOURCE("z_first", "e = 'é'\ndef f(a):\n    return a < 1\n")
    second = SOURCE("a_second", "def g(b):\n    return b < 2\n")
    broken = "honest-x/src/honest_x/broken.py"
    def CHANGE(row, column, end, kind, original, replacement):
        return {"location": f"Point(row={row}, column={column})-Point(row={row}, column={end})", "change_kind": kind, "original": original, "replacement": replacement}
    placed = CHANGE(2, 13, 14, "comparison_swap", "<", "<=")
    same = CHANGE(2, 15, 16, "constant_replace", "1", "1")
    nowhere = CHANGE(9, 0, 1, "constant_replace", "1", "0")
    mismatch = CHANGE(2, 15, 16, "constant_replace", "7", "0")
    later = CHANGE(1, 13, 14, "comparison_swap", "<", "<=")
    for item, text, character in ((placed, first["text"], b"<"), (same, first["text"], b"1"),
                                   (mismatch, first["text"], b"1"), (later, second["text"], b"<")):
        offset = text.encode().index(character)
        item["span"] = {"start_byte": offset, "end_byte": offset + 1}
    parsed = {"changes": {second["unit"]: [later], first["unit"]: [placed, same, nowhere, mismatch]}, "unparsed": [broken]}
    got = build_inventory([first, second], parsed)
    rows = [(first, placed), (first, same), (first, nowhere), (first, mismatch), (second, later)]
    def SEEN(candidate):
        return {key: candidate[key] for key in ("unit", "change_kind", "location", "original", "replacement", "label", "splice")}
    splices = [None, "no_change", "unknown_site", "original_mismatch", None]
    expect = [{"unit": s["unit"], "change_kind": c["change_kind"], "location": c["location"], "original": c["original"], "replacement": c["replacement"],
               "label": f"{s['unit']}:{c['change_kind']} {c['original']}->{c['replacement']}@{c['location']}",
               "splice": None if cause is None else {"observation": "unspliced", "cause": cause}} for (s, c), cause in zip(rows, splices)]
    CHECK(bad, "candidates", [SEEN(candidate) for candidate in got["candidates"]], expect)
    start = first["text"].encode().index(b"<")
    CHECK(bad, "span counts bytes", got["candidates"][0]["span"] if got["candidates"] else None, {"start_byte": start, "end_byte": start + 1})
    CHECK(bad, "jobs", got["jobs"], [
        {"position": 0, "fqmn": first["fqmn"], "path": first["path"], "source": "e = 'é'\ndef f(a):\n    return a <= 1\n"},
        {"position": 4, "fqmn": second["fqmn"], "path": second["path"], "source": "def g(b):\n    return b <= 2\n"}])
    CHECK(bad, "unparsed", got["unparsed"], [broken])
    return bad
