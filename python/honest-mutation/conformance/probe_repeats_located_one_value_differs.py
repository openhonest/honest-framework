# scenario: repeats_located tells two identities apart by any one identity value
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::repeats_located -> feature=specs/features/honest-mutation.feature::repeats_located tells two identities apart by any one identity value -> test=python/honest-mutation/conformance/probe_repeats_located_one_value_differs.py::probe_repeats_located_one_value_differs
"""repeats_located tells two identities apart by any one identity value."""

from honest_mutation.capture import repeats_located


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def candidate(unit="honest-x/src/honest_x/a.py", change_kind="compare", location="a.py:1", original="<", replacement="<=", label="L1", span=(10, 11), splice=None):
    return {"unit": unit, "change_kind": change_kind, "location": location, "original": original, "replacement": replacement, "label": label, "span": None if span is None else {"start_byte": span[0], "end_byte": span[1]}, "splice": splice}


def probe_repeats_located_one_value_differs():
    bad = []
    rows = [
        ("unit", candidate(unit="honest-x/src/honest_x/b.py")),
        ("change kind", candidate(change_kind="num")),
        ("span start", candidate(span=(9, 11))),
        ("span end", candidate(span=(10, 12))),
        ("original", candidate(original=">")),
        ("replacement", candidate(replacement="==")),
    ]
    for name, other in rows:
        check(bad, name, repeats_located([candidate(), other]), False)
    return bad
