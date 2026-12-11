"""The toggle conditions and the state change as a value (sections 5.1, 5.3).

The toggle endpoint is polymorphic over the vocabulary: it does not know which flag it is setting. Both
of its checks and the change itself are pure functions over the vocabulary and the held state value; the
route is the integration boundary that holds the value, verifies the signature, and emits the event.
"""

from honest_type import err, fault, ok


# inherits: hd=python/honest-features/honest-features.hd::validate_toggle -> feature=specs/features/honest-features.feature::validate_toggle checks the flag and state of a request -> test=python/honest-features/conformance/laws_hf.py::_law_validate_toggle
# hd: validate_toggle
def validate_toggle(features, flag, state):
    """The toggle request conditions (section 5.1): the flag must be declared and the state must be one
    of its declared states. Returns ok({flag, state}) or a client fault. Pure."""
    known_flag = flag in features
    valid_state = known_flag and state in features[flag]["states"]
    outcomes = {
        (False, False): lambda: err(fault("unknown_flag", f"'{flag}' is not a declared flag", "client", [], detail=flag)),
        (True, False): lambda: err(fault("invalid_state", f"'{state}' is not a state of '{flag}'", "client", [], detail=state)),
        (True, True): lambda: ok({"flag": flag, "state": state}),
    }
    return outcomes[known_flag, valid_state]()


# inherits: hd=python/honest-features/honest-features.hd::apply_toggle -> feature=specs/features/honest-features.feature::apply_toggle returns the previous state and a new state value -> test=python/honest-features/conformance/laws_hf.py::_law_apply_toggle
# hd: apply_toggle
def apply_toggle(current, flag, new):
    """Apply a state change as a value (section 5.3): the previous state and a new state value with the
    flag updated. Pure — `current` is not mutated, so the caller swaps in the returned value."""
    return {"previous": current[flag], "state": {**current, flag: new}}
