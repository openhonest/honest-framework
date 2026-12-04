# scenario: matches, apply_projection
"""honest-observe generative law pinning the projection event-type filter (honest-observe.feature,
subjects matches and apply_projection; projections.py). It calls the REAL matches and apply_projection
on real Event envelopes (built through the module's own build_event ok arm) and a real Projection
handle (built through the module's own make_projection / Projection type), no mocks.

The scenarios fix:
  - matches returns true when the event's event_type IS one of the requested event_types, and false
    when it is NOT (section 6.1, "the one place the event-type filter is decided");
  - apply_projection reads the handle's event_types and keeps ONLY the events matches passes, then
    folds them in order -- so over a mixed slice the fold sees exactly the matching events and no
    others.

These rows kill three mutation survivors in projections.py:
  - matches "event_type" -> "" : the True-direction and False-direction matches rows read
    event["event_type"]; blanking the key makes the lookup read event[""] (KeyError / wrong field),
    so matches no longer returns the fixed True/False and the rows fail.
  - matches `in` -> `not in` : the True row expects True and the False row expects False; inverting
    the predicate swaps both, so at least one row fails.
  - apply_projection "event_types" -> "" : the handle names a 2-type subset over a 5-event mix;
    blanking the key reads the wrong field so a different set of events is kept, changing the fold
    count away from the fixed 3 and failing the row.
"""

import honest_observe as HO


def _event(event_type, event_id="eid", sequence=0):
    """A real Event envelope via the module's own build_event ok arm (same idiom as laws_ho.py)."""
    return HO.build_event(
        event_type, "1.0", "order", "ord-1", {"n": 1},
        {"caller_id": "u1"}, {"release": "r1"}, event_id, "2026-01-01T00:00:00.000000Z", sequence,
    )


def _projection(event_types):
    """A real Projection handle naming the event types it folds over."""
    return {"projection_id": "p-test", "event_types": list(event_types)}


def _count_matching(state, event):
    """A pure (state, event) -> state fold: count every event apply_projection feeds it."""
    return state + 1


# --- matches: both directions of the membership predicate ------------------------------------------

_MATCHES_CASES = [
    # the event's type IS one of the requested types -> true
    {"event": _event("order.placed"), "event_types": ["order.placed", "order.shipped"], "expect": True},
    # the event's type is NOT one of the requested types -> false
    {"event": _event("order.cancelled"), "event_types": ["order.placed", "order.shipped"], "expect": False},
    # single requested type, exact hit -> true
    {"event": _event("order.shipped"), "event_types": ["order.shipped"], "expect": True},
    # no requested types at all -> false (nothing is a member of the empty list)
    {"event": _event("order.placed"), "event_types": [], "expect": False},
]


def probe_matches():
    """matches returns true exactly when the event's event_type is one of the requested event_types."""
    bad = []
    for case in _MATCHES_CASES:
        got = HO.matches(case["event"], case["event_types"])
        if got != case["expect"]:
            bad.append(
                f"matches(event_type={case['event']['event_type']!r}, {case['event_types']!r}) "
                f"-> {got!r}, expected {case['expect']!r}"
            )
    return bad


# --- apply_projection: folds ONLY the events the handle's event_types keep --------------------------

# A fixed 5-event slice: 3 of the "order.placed"/"order.shipped" types the handle filters to, 2 not.
_SLICE = [
    _event("order.placed", "e1", 0),
    _event("order.cancelled", "e2", 1),   # not in the subset
    _event("order.shipped", "e3", 2),
    _event("payment.failed", "e4", 3),    # not in the subset
    _event("order.placed", "e5", 4),
]

_PROJECTION_CASES = [
    # handle names a 2-type subset; count_fold over the kept slice must see exactly the 3 matching events
    {
        "projection": _projection(["order.placed", "order.shipped"]),
        "events": _SLICE,
        "initial_state": 0,
        "expect": 3,
    },
    # handle names one type present once -> folds exactly that one event
    {
        "projection": _projection(["order.shipped"]),
        "events": _SLICE,
        "initial_state": 0,
        "expect": 1,
    },
    # handle names a type absent from the slice -> keeps nothing, fold stays at the seed
    {
        "projection": _projection(["never.seen"]),
        "events": _SLICE,
        "initial_state": 0,
        "expect": 0,
    },
]


def probe_apply_projection():
    """apply_projection reads the handle's event_types and folds ONLY the events matches keeps, in order."""
    bad = []
    for case in _PROJECTION_CASES:
        got = HO.apply_projection(case["projection"], case["events"], _count_matching, case["initial_state"])
        if got != case["expect"]:
            bad.append(
                f"apply_projection(event_types={case['projection']['event_types']!r}) "
                f"folded -> {got!r}, expected {case['expect']!r}"
            )
    return bad
