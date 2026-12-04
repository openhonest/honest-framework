"""Projections: the event-type filter predicate and the pure fold over a filtered slice
(honest-observe.hd, section 6).

matches is the one place the event-type filter is decided, so apply_projection folds over exactly the
events a projection asked for and no others. The filter lives in the Projection handle: apply_projection
reads projection["event_types"] rather than take a duplicate argument beside it. The filtered slice is
reduced with the caller's pure accumulator through functools.reduce over a filter, so no imperative loop
or branch decides the fold (P01). Both are pure: no I/O, no mutation, so a projection cannot drift from
the log.
"""

from functools import reduce

from honest_observe.types import Projection


def matches(event, event_types):
    """The projection filter predicate: true when the event's type is one of the requested types
    (section 6.1). Pure: a membership test, no world, no fault."""
    return event["event_type"] in event_types


def apply_projection(projection, events, fold, initial_state):
    """Run a projection: read the handle's event_types, keep only the events matches passes, then fold
    the kept events in order into a derived read model with the caller's pure accumulator (section
    6.1). fold is the pure (state, event) -> state function, initial_state its seed. No I/O and no
    mutation: the fold returns new state each step."""
    event_types = projection["event_types"]
    kept = filter(lambda event: matches(event, event_types), events)
    return reduce(fold, kept, initial_state)
