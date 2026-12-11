"""The flag vocabulary and the flag state as a value (sections 2-3).

The vocabulary is static code: each flag declares its complete set of states and the initial value it
holds at startup. The flag state is ephemeral data, built from the vocabulary and threaded as a value —
never a module global — so `feature_state` stays a pure lookup and honest-features passes its own gate.
"""

from honest_type import err, fault, ok


# A flag entry carries exactly these two keys (section 2.1): no metadata leaks into the runtime vocabulary.
_FLAG_KEYS = {"states", "initial_value"}


# inherits: hd=python/honest-features/honest-features.hd::validate_vocabulary -> feature=specs/features/honest-features.feature::validate_vocabulary checks each flag's states and initial value -> test=python/honest-features/conformance/laws_hf.py::_law_validate_vocabulary
# inherits: hd=python/honest-features/honest-features.hd::validate_vocabulary -> feature=specs/features/honest-features.feature::validate_vocabulary aggregates offending flag names once -> test=python/honest-features/conformance/laws_hf.py::_law_validate_vocabulary
# hd: validate_vocabulary
def validate_vocabulary(features):
    """Every flag entry obeys the vocabulary rules (section 2.1): exactly the keys `states` and
    `initial_value`, a `states` collection of at least two distinct members, and an `initial_value` that is
    one of them. Returns ok(features) or a client fault naming the offenders — a malformed entry is a clean
    fault, never a KeyError. Pure."""
    # Check the entry's shape before reading either of its declared fields.
    valid_states = lambda states, spec: (
        isinstance(states, (list, set, tuple, frozenset))  # honest: ignore HC-P005: validating an incoming declaration
        and len(set(states)) >= 2
        and spec["initial_value"] in states
    )
    invalid = filter(
        lambda entry: not (set(entry[1]) == _FLAG_KEYS and valid_states(entry[1]["states"], entry[1])),
        features.items(),
    )
    bad = [flag for flag, _ in invalid]
    outcomes = {
        True: lambda: err(fault("invalid_vocabulary", f"flags violate the vocabulary rules: {bad}", "client", [], detail=bad)),
        False: lambda: ok(features),
    }
    return outcomes[bool(bad)]()


# inherits: hd=python/honest-features/honest-features.hd::initial_state -> feature=specs/features/honest-features.feature::initial_state builds the startup state from the initial values -> test=python/honest-features/conformance/laws_hf.py::_law_initial_state
# hd: initial_state
def initial_state(features):
    """The flag state at startup: each flag at its declared initial_value (section 3). Pure, no I/O. The
    application calls it once and holds the returned value."""
    return {flag: spec["initial_value"] for flag, spec in features.items()}


# inherits: hd=python/honest-features/honest-features.hd::feature_state -> feature=specs/features/honest-features.feature::feature_state reads a flag from the state value -> test=python/honest-features/conformance/laws_hf.py::_law_feature_state
# hd: feature_state
def feature_state(state, flag):
    """The current state of a flag, read from the state value (section 3). Pure lookup — a flag absent
    from the vocabulary is caught statically by HF001, so a flag reaching here is always present."""
    return state[flag]
