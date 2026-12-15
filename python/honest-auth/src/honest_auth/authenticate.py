"""The boundary flow and the status mapping (honest-auth-architecture.md §2.2, §2.3, §2.5).
authenticate runs the provider's injected recognizer and resolver and returns the resolved Actor or a
typed failure; fault_status turns a Fault into the HTTP status the boundary returns. honest-auth
performs no I/O here: the recognizer and resolve_actor are injected provider callables, and the real
reads live inside resolve_actor at the application's request boundary. Pure composition over them.
"""

from collections.abc import Mapping, Sequence

from honest_type import is_fault

from honest_auth._util import _pick
from honest_auth.types import MALFORMED_CODE, PROVIDER_ERROR, PROVIDER_ERROR_STATUS, auth_fault


# inherits: hd=python/honest-auth/honest-auth.hd::authenticate -> feature=specs/features/honest-auth.feature::authenticate rejects a token that fails actor_recognizer before resolve_actor -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::_authenticate
# hd: authenticate
def authenticate(provider, token):
    """Run the provider's recognizer and resolver and return the resolved Actor or a typed failure
    (§2.2, §2.3). A token the recognizer rejects returns malformed_token before resolve_actor. A fault
    from resolve_actor is returned unchanged, and so is a value that meets the five Actor membership
    conditions. Any other return becomes provider_contract_violation. An exception from an injected
    callable propagates. Pure composition over the injected callables."""

    # inherits: hd=python/honest-auth/honest-auth.hd::_is_member -> feature=specs/features/honest-auth.feature::_is_member rejects non-Actors before provider membership -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::_authenticate
    # hd: _is_member
    def _is_member(value):
        # Conditions 1, 2 and 4 are the framework's and are tested before actor_contract (§2.3), so a
        # provider's predicate cannot admit them. Condition 3, not a fault, is settled by the caller.
        empty = isinstance(value, (Sequence, Mapping)) and len(value) == 0
        envelope = isinstance(value, Mapping) and set(value) in ({"ok"}, {"err"})
        return value is not None and not empty and not envelope and bool(provider["actor_contract"](value))

    # inherits: hd=python/honest-auth/honest-auth.hd::_resolved -> feature=specs/features/honest-auth.feature::_resolved preserves legitimate resolution and refuses invalid results -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::_authenticate
    # hd: _resolved
    def _resolved():
        value = provider["resolve_actor"](token)
        return _pick(
            is_fault(value) or _is_member(value),
            lambda: value,
            lambda: auth_fault(
                "server",
                PROVIDER_ERROR,
                "provider_contract_violation",
                "resolve_actor returned neither an Actor nor a fault; fix the provider's resolver",
                {"provider": provider["name"]},
            ),
        )

    return _pick(
        _recognizes_token(provider["actor_recognizer"], token),
        _resolved,
        lambda: auth_fault(
            "client",
            "unauthenticated",
            MALFORMED_CODE,
            "token does not match the provider's actor_recognizer; it is rejected before resolution",
            {"token_class": "malformed"},
        ),
    )


# inherits: hd=python/honest-auth/honest-auth.hd::fault_status -> feature=specs/features/honest-auth.feature::fault_status answers 500 for provider_error -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::_status
# hd: fault_status
def fault_status(provider, fault):
    """Translate an AuthFault into the HTTP status the boundary returns (§2.5). provider_error answers
    500 from the framework's own entry. Every other auth_category is read from the provider's
    fault_mapping; an unmapped one is a provider bug the bare read surfaces at once. Pure."""
    return _pick(
        fault["auth_category"] == PROVIDER_ERROR,
        lambda: PROVIDER_ERROR_STATUS,
        lambda: provider["fault_mapping"][fault["auth_category"]],
    )


# inherits: hd=python/honest-auth/honest-auth.hd::_recognizes_token -> feature=specs/features/honest-auth.feature::_recognizes_token dispatches to a predicate or finite Set -> test=python/honest-auth/conformance/laws_ha.py::_law_authenticate
# hd: _recognizes_token
def _recognizes_token(recognizer, token):
    return _pick(
        callable(recognizer),
        lambda: bool(recognizer(token)),
        lambda: (token is None or isinstance(token, str)) and token in recognizer,
    )
