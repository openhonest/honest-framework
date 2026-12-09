# scenario: read_changes marks a unit unparsed for each kind of parse trouble
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_changes -> feature=specs/features/honest-mutation.feature::read_changes marks a unit unparsed for each kind of parse trouble
"""read_changes marks a unit unparsed for each kind of parse trouble."""

from honest_test import mutate_source
from honest_mutation.run import read_changes


def SOURCE(name, text):
    return {"unit": f"honest-x/src/honest_x/{name}.py", "fqmn": f"honest_x.{name}", "path": f"/root/honest-x/src/honest_x/{name}.py", "text": text}


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


GOOD = "def f(a):\n    return a < 1\n"
OTHER = "def g(b):\n    return b and True\n"


def probe_read_changes_unparsed_units():
    bad = []
    # A missing node and an error node are real inputs. The generator also answers a Fault for both.
    sources = [SOURCE("good", GOOD), SOURCE("missing", "def f(:\n"), SOURCE("error", "x = (1\n")]
    got = read_changes(sources)
    CHECK(bad, "unparsed", got["unparsed"], [sources[1]["unit"], sources[2]["unit"]])
    CHECK(bad, "changes only for the good unit", got["changes"], {sources[0]["unit"]: mutate_source(GOOD)})
    CHECK(bad, "trees only for the good unit", sorted(got["trees"]), [sources[0]["unit"]])
    return bad
