"""The taxonomy of state kinds and the mutator lookup (honest-state-architecture.md §1.2).

The ten kinds of state are a fixed, closed set. Each row carries the spec's three columns: the kind
word, where that kind lives (store), and the one piece of code allowed to change it (mutator). The
acceptance test of §1.2 — every kind names exactly one mutator — is true by construction here: every
row carries one mutator string.
"""

from typing import TypedDict


class StateKind(TypedDict):
    """One row of the §1.2 taxonomy: the kind word, its home store, and its single mutator."""

    kind: str
    store: str
    mutator: str


# inherits: hd=python/honest-state/honest-state.hd::state_kinds -> feature=specs/features/honest-state.feature::state_kinds -> test=python/honest-state/conformance/laws_hs.py::_law_state_kinds
# hd: state_kinds
def state_kinds() -> list[StateKind]:
    """Return the whole §1.2 taxonomy as data: one row per state kind, ten rows, each naming its
    kind, its home store and its single mutator. Takes no argument and reads nothing — the taxonomy
    is a fixed table of literals."""
    return [
        {"kind": "individual_user",   "store": "manifest-declared regions of the DOM",                                         "mutator": "the user (any user-initiated action)"},
        {"kind": "server_sse",        "store": "non-declared regions of the DOM (alerts/notifications)",                       "mutator": "the server / alert source (honest-alerts)"},
        {"kind": "shared_session",    "store": "a shared store (scale-out)",                                                   "mutator": "the auth provider"},
        {"kind": "persisted_domain",  "store": "the database",                                                                "mutator": "a declared honest-persist write boundary"},
        {"kind": "cache",             "store": "at / preferably across an I/O boundary",                                       "mutator": "refresh-from-source (only write)"},
        {"kind": "transient_request", "store": "the chain (the manifest), in-memory",                                         "mutator": "a link's return value (functional threading)"},
        {"kind": "static_config",     "store": "process memory, frozen at startup",                                           "mutator": "startup (then read-only)"},
        {"kind": "dynamic_config",    "store": "an external flag store",                                                      "mutator": "the flag service (app only reads)"},
        {"kind": "contended_writes",  "store": "on the other side of a queue",                                                "mutator": "the queue's single consumer"},
        {"kind": "composed_value",    "store": "held by the orchestrator in memory, persisted when it must survive a restart", "mutator": "the orchestrator (it applies each pure function's return)"},
    ]


# inherits: hd=python/honest-state/honest-state.hd::mutator_of -> feature=specs/features/honest-state.feature::mutator_of -> test=python/honest-state/conformance/laws_hs.py::_law_mutator_of
# hd: mutator_of
def mutator_of(kind: object) -> str | dict:
    """Return the declared mutator or a fault naming the invalid kind and the supported kinds."""
    mutators = {row["kind"]: row["mutator"] for row in state_kinds()}
    match kind:
        case str():
            match kind in mutators:
                case True:
                    return mutators[kind]
    return {
        "is_err": True,
        "category": "server",
        "code": "invalid_state_kind",
        "message": f"Unknown state kind {kind!r}; choose one of the declared state kinds",
        "results": [],
        "detail": {"kind": kind, "supported": sorted(mutators)},
    }
