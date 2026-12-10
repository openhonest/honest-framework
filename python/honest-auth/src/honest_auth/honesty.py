"""The executable authentication-honesty verifier and the determinism check
(honest-auth-architecture.md §4.4, §4.7). A provider's honesty is checked, not asserted: the verifier
folds every token class through authenticate and the per-class outcome table, and reports the classes
whose outcome was wrong. Pure over the provider's injected generator and resolver — deterministic and
mock-free.
"""

from honest_type import is_fault

from honest_auth._util import _pick
from honest_auth.authenticate import authenticate, fault_status
from honest_auth.types import DEFAULT_STATUS, MALFORMED_CODE, PROVIDER_ERROR, auth_fault

# The status a class expects: the provider's override entry, or 401 when it has none (§2.7).
_expected = lambda cls, override: _pick(cls in override, lambda: override[cls], lambda: DEFAULT_STATUS)

# The fault and status test the four failing classes share (§4.7). provider_error is refused before
# any status is compared, so an override of 500 cannot admit it.
_failed_as_expected = lambda cls, provider, result: (
    is_fault(result)
    and result.get("auth_category") != PROVIDER_ERROR
    and result.get("auth_category") in provider["fault_mapping"]
    and fault_status(provider, result) == _expected(cls, provider["expected_status_override"])
)


# inherits: hd=python/honest-auth/honest-auth.hd::_expect_actor -> feature=specs/features/honest-auth.feature::_expect_actor checks the valid token class resolved to an Actor -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::verdict_table
# hd: _expect_actor
def _expect_actor(cls, provider, accepted, result):
    """The checker for the valid class (§4.7): true when result is not a fault. authenticate has
    already applied the Actor membership rule."""
    return not is_fault(result)


# inherits: hd=python/honest-auth/honest-auth.hd::_expect_gated_fault -> feature=specs/features/honest-auth.feature::_expect_gated_fault checks revoked, expired and forged failed at resolution -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::verdict_table
# hd: _expect_gated_fault
def _expect_gated_fault(cls, provider, accepted, result):
    """The checker for revoked, expired and forged (§4.7): the recognizer accepted the token and it
    failed at resolution with the expected status."""
    return accepted and _failed_as_expected(cls, provider, result)


# inherits: hd=python/honest-auth/honest-auth.hd::_expect_missing_fault -> feature=specs/features/honest-auth.feature::_expect_missing_fault checks the missing class with either recognizer answer -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::verdict_table
# hd: _expect_missing_fault
def _expect_missing_fault(cls, provider, accepted, result):
    """The checker for missing (§4.7): the same fault and status test, whether or not the recognizer
    accepted the token."""
    return _failed_as_expected(cls, provider, result)


# inherits: hd=python/honest-auth/honest-auth.hd::_expect_recognizer_reject -> feature=specs/features/honest-auth.feature::_expect_recognizer_reject checks the malformed class was rejected at the recognizer -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::verdict_table
# hd: _expect_recognizer_reject
def _expect_recognizer_reject(cls, provider, accepted, result):
    """The checker for malformed (§4.7): the recognizer rejected the token, the result is the
    malformed_token fault and its status is 401."""
    return (
        not accepted
        and is_fault(result)
        and result.get("code") == MALFORMED_CODE
        and fault_status(provider, result) == DEFAULT_STATUS
    )


# The token-class-to-expected-outcome table the verifier folds each class through (§4.7). Its keys
# are the six token classes, so a verifier that silently checked only one could not ship green.
_CLASS_OUTCOME = {
    "valid": _expect_actor,
    "revoked": _expect_gated_fault,
    "expired": _expect_gated_fault,
    "malformed": _expect_recognizer_reject,
    "missing": _expect_missing_fault,
    "forged": _expect_gated_fault,
}


# inherits: hd=python/honest-auth/honest-auth.hd::authentication_honesty -> feature=specs/features/honest-auth.feature::authentication_honesty fails a class that returns provider_error -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::_honesty
# hd: authentication_honesty
def authentication_honesty(provider, context):
    """The executable authentication-honesty verifier (§4.7). For each token class it generates a
    token against context, asks the recognizer whether it accepts it, sends it through authenticate
    and applies the class's checker. It returns the provider unchanged, or dishonest_provider listing
    every wrong class. An exception from a provider callable propagates."""

    # inherits: hd=python/honest-auth/honest-auth.hd::_class_wrong -> feature=specs/features/honest-auth.feature::_class_wrong reports the bad token class even for a matching error status -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::_honesty
    # hd: _class_wrong
    def _class_wrong(cls, checker, accepted, result):
        return not checker(cls, provider, accepted, result)

    wrong = []
    for cls, checker in _CLASS_OUTCOME.items():
        token = provider["test_token_generator"](cls, context)
        accepted = bool(provider["actor_recognizer"](token))
        result = authenticate(provider, token)
        wrong.extend(_pick(_class_wrong(cls, checker, accepted, result), lambda: (cls,), tuple))
    return _pick(
        not wrong,
        lambda: provider,
        lambda: auth_fault(
            "server",
            PROVIDER_ERROR,
            "dishonest_provider",
            f"the provider's authentication is dishonest for these token classes: {wrong}",
            {"wrong_classes": wrong},
        ),
    )


# inherits: hd=python/honest-auth/honest-auth.hd::resolve_actor_deterministic -> feature=specs/features/honest-auth.feature::resolve_actor_deterministic reports whether the same token resolves twice alike -> test=python/honest-auth/conformance/laws_ha.py::_law_resolve_actor_deterministic
# hd: resolve_actor_deterministic
def resolve_actor_deterministic(provider, token):
    """Resolve the same token twice under the same backing state and report whether the two results
    agree (§4.4, §4.7). It calls the injected resolve_actor twice and compares their determinism keys
    — two Actors that match, or two faults of the same auth_category — returning true when they agree and
    false when they differ. Pure over the injected resolver; it reads no world of its own and
    propagates no honest-auth fault."""

    # inherits: hd=python/honest-auth/honest-auth.hd::_determinism_key -> feature=specs/features/honest-auth.feature::_determinism_key compares equal fault categories and distinct actors -> test=python/honest-auth/conformance/laws_ha.py::_law_resolve_actor_deterministic
    # hd: _determinism_key
    def _determinism_key(result):
        # Reduce a result to the value two calls must agree on (§4.4): a fault's auth_category, or an
        # actor itself. Two faults agree when those match; two actors agree when they are
        # equal; a fault and an actor never agree, because their keys differ in the first position.
        return _pick(
            is_fault(result),
            lambda: ("fault", result.get("auth_category")),
            lambda: ("actor", result),
        )

    first = provider["resolve_actor"](token)
    second = provider["resolve_actor"](token)
    return _determinism_key(first) == _determinism_key(second)
