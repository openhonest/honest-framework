# scenario: read_changes returns the changes and clean tree of each unit that parsed
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_changes -> feature=specs/features/honest-mutation.feature::read_changes returns the changes and clean tree of each unit that parsed
"""read_changes returns the changes and clean tree of each unit that parsed."""

from honest_test import mutate_source
from honest_mutation.run import read_changes


def SOURCE(name, text):
    return {"unit": f"honest-x/src/honest_x/{name}.py", "fqmn": f"honest_x.{name}", "path": f"/root/honest-x/src/honest_x/{name}.py", "text": text}


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


GOOD = "def f(a):\n    return a < 1\n"
OTHER = "def g(b):\n    return b and True\n"


def probe_read_changes_parsed_units():
    bad = []
    sources = [SOURCE("a", GOOD), SOURCE("b", OTHER)]
    got = read_changes(sources)
    CHECK(bad, "changes", got["changes"], {s["unit"]: mutate_source(s["text"]) for s in sources})
    CHECK(bad, "trees", {unit: tree.root_node.text for unit, tree in got["trees"].items()}, {s["unit"]: s["text"].encode() for s in sources})
    CHECK(bad, "unparsed", got["unparsed"], [])
    return bad
