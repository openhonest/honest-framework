# scenario: repeats_located ignores the values outside the identity
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::repeats_located -> feature=specs/features/honest-mutation.feature::repeats_located ignores the values outside the identity -> test=python/honest-mutation/conformance/probe_repeats_located_outside_identity.py::probe_repeats_located_outside_identity
"""repeats_located ignores the values outside the identity."""

from honest_mutation.capture import repeats_located


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def candidate(unit="honest-x/src/honest_x/a.py", change_kind="compare", location="a.py:1", original="<", replacement="<=", label="L1", span=(10, 11), splice=None):
    return {"unit": unit, "change_kind": change_kind, "location": location, "original": original, "replacement": replacement, "label": label, "span": None if span is None else {"start_byte": span[0], "end_byte": span[1]}, "splice": splice}


def probe_repeats_located_outside_identity():
    bad = []
    rows = [
        ("location", candidate(location="a.py:2")),
        ("label", candidate(label="L2")),
        ("splice", candidate(splice={"observation": "unspliced", "cause": "original_mismatch"})),
    ]
    for name, other in rows:
        check(bad, name, repeats_located([candidate(), other]), True)
    return bad
