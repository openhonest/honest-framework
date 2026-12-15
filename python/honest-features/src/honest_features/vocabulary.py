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
    """Check the exact flag-entry keys, set of string states, and declared initial string (§2.1).

    Return the original vocabulary or one client Fault naming the invalid entries in order.
    """
    valid_states = lambda states, initial: (
        type(states) is set
        and len(states) >= 2
        and all(type(state) is str for state in states)
        and type(initial) is str
        and initial in states
    )
    invalid = filter(
        lambda entry: not (
            type(entry[0]) is str
            and type(entry[1]) is dict
            and set(entry[1]) == _FLAG_KEYS
            and valid_states(entry[1]["states"], entry[1]["initial_value"])
        ),
        features.items(),
    )
    bad = [str(flag) for flag, _ in invalid]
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
