"""The DOM decomposition (honest-state-architecture.md §1.3).

Every part of the DOM is exactly one of three sources, and each source maps to one classification. The
mapping is table data, not control flow: the three handlers are named and counted, and classify_dom_region
dispatches a region's source through the table. source is one of the three RegionSource words, so the
lookup resolves to exactly one handler for a declared word.
An unknown source produces a fault naming the supported sources.
"""

# inherits: hd=python/honest-state/honest-state.hd::user_state_region -> feature=specs/features/honest-state.feature::user_state_region -> test=python/honest-state/conformance/laws_hs.py::_law_classify_dom_region
# hd: user_state_region
def user_state_region() -> str:
    """The dom_region_dispatch handler for a manifest-declared region: the fixed classification
    'user_state' (§1.3), whose single mutator is the user."""
    return "user_state"


# inherits: hd=python/honest-state/honest-state.hd::server_state_region -> feature=specs/features/honest-state.feature::server_state_region -> test=python/honest-state/conformance/laws_hs.py::_law_classify_dom_region
# hd: server_state_region
def server_state_region() -> str:
    """The dom_region_dispatch handler for a server/SSE-driven region: the fixed classification
    'server_state' (§1.3), whose single mutator is the server / alert source, a legitimate second
    mutator of the DOM (honest and disjoint)."""
    return "server_state"


# inherits: hd=python/honest-state/honest-state.hd::side_effect_region -> feature=specs/features/honest-state.feature::side_effect_region -> test=python/honest-state/conformance/laws_hs.py::_law_classify_dom_region
# hd: side_effect_region
def side_effect_region() -> str:
    """The dom_region_dispatch handler for any other region: the fixed classification 'side_effect'
    (§1.3), a derived projection of user state and server state with no mutator of its own,
    re-derived and never written."""
    return "side_effect"


# inherits: hd=python/honest-state/honest-state.hd::classify_dom_region -> feature=specs/features/honest-state.feature::classify_dom_region -> test=python/honest-state/conformance/laws_hs.py::_law_classify_dom_region
# hd: classify_dom_region
def classify_dom_region(source: object) -> str | dict:
    """Return the classification or a fault naming the invalid source and the supported sources."""
    dom_region_dispatch = {
        "manifest_declared": user_state_region,
        "server_driven": server_state_region,
        "other": side_effect_region,
    }
    match source:
        case str():
            match source in dom_region_dispatch:
                case True:
                    return {key: handler() for key, handler in dom_region_dispatch.items()}[source]
    return {
        "is_err": True,
        "category": "server",
        "code": "invalid_region_source",
        "message": f"Unknown DOM region source {source!r}; choose one of the declared sources",
        "results": [],
        "detail": {"source": source, "supported": sorted(dom_region_dispatch)},
    }
