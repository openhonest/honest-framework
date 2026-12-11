"""honest-auth conformance laws: the plugin contract, the value registry, the boundary flow, and the
executable authentication-honesty verifier, each exercised over a synthetic provider built here.

honest-auth owns no world: every function is pure composition over a provider's injected callables
(honest-auth-architecture.md §1, §2). So these laws build one synthetic AuthProvider — a recognizer, a
resolver, a token generator and a fault mapping — and drive the real functions through it: registration
and its two failures (§3), the boundary flow's two paths (§2.2, §2.3), the per-class outcome table
(§4.7), the honesty verifier on an honest and a dishonest provider (§4.7), the determinism check (§4.4),
and the HTTP-status mapping (§2.5). A fault is a bare union arm carrying the reserved is_err tag,
recognized by honest-type's is_fault, never raised and never enveloped (§2). Pure assertions: data and
injected callables in, data out, no mocks.
"""

from honest_type import is_fault

import honest_auth as A
from honest_auth import (
    auth_fault,
    authenticate,
    authentication_honesty,
    empty_registry,
    fault_status,
    register_auth_provider,
    registered_provider,
    resolve_actor_deterministic,
    validate_provider,
)

NOTHING = A.NOTHING

# The recognizer-reject code authenticate stamps on a token that fails actor_recognizer, the code
# _expect_recognizer_reject keys on to tell a recognizer reject from a resolution fault (§2.2, §4.7).
_MALFORMED_CODE = "malformed_token"

# --- the synthetic provider ------------------------------------------------------------------------
# A provider is a record of callables (§2). The dev wire format is any string beginning "tok:"; a token
# that does not match is malformed and never reaches the resolver. The resolver maps four live tokens to
# an Actor or a resolution fault; a token it does not know resolves to an unauthenticated fault.

_ACTOR = {"user_id": "u1"}

_RESOLVE = {
    "tok:valid":   dict(_ACTOR),
    "tok:revoked": auth_fault("client", "revoked", "revoked", "the token was revoked", {}),
    "tok:expired": auth_fault("client", "expired", "expired", "the token has expired", {}),
    "tok:forged":  auth_fault("client", "forged", "forged", "the token maps to no identity", {}),
}

# The token each class is generated as (§2.4). malformed and missing do not match the recognizer.
_TOKENS = {
    "valid":     "tok:valid",
    "revoked":   "tok:revoked",
    "expired":   "tok:expired",
    "malformed": "garbage",
    "missing":   "",
    "forged":    "tok:forged",
}


def _recognizer(token):
    return isinstance(token, str) and token.startswith("tok:")


def _resolver(token):
    return _RESOLVE.get(token, auth_fault("client", "unauthenticated", "unresolved", "no identity", {}))


def _generator(cls, context):
    return _TOKENS[cls]


def _provider(**override):
    """A well-formed synthetic provider, with named fields overridable to build the malformed and
    dishonest variants the laws need."""
    base = {
        "name": "dev",
        "actor_recognizer": _recognizer,
        "resolve_actor": _resolver,
        "test_token_generator": _generator,
        "fault_mapping": {"unauthenticated": 401, "expired": 401, "revoked": 401, "forged": 401, "forbidden": 403, "conflict": 409},
        "actor_contract": lambda value: "user_id" in value,
        "expected_status_override": {},
    }
    base.update(override)
    return base


# --- laws ------------------------------------------------------------------------------------------


def _law_exports():
    bad = []
    # The seven .hd import entries are the public surface — exactly these, in __all__.
    import_entries = [
        "empty_registry", "register_auth_provider", "registered_provider", "authenticate",
        "fault_status", "authentication_honesty", "resolve_actor_deterministic",
    ]
    # Reached only by invokes or the dispatch table, so importable attributes but not exported.
    internal = ["auth_fault", "validate_provider", "_expect_actor", "_expect_gated_fault", "_expect_missing_fault", "_expect_recognizer_reject"]
    all_ = getattr(A, "__all__", None)
    if all_ is None:
        bad.append("honest_auth declares no __all__")
        return bad
    if sorted(all_) != sorted(import_entries):
        bad.append(f"__all__ must be exactly the seven import entries {sorted(import_entries)}: {sorted(all_)}")
    missing = [n for n in import_entries + internal if not hasattr(A, n)]
    if missing:
        bad.append(f"these functions are not importable: {missing}")
    return bad


def _law_auth_fault():
    bad = []
    f = auth_fault("server", "provider_error", "already_registered", "a provider is already active", {"existing": "dev"})
    if f.get("is_err") is not True:
        bad.append(f"auth_fault must set is_err true, the reserved arm tag: {f}")
    if not is_fault(f):
        bad.append("auth_fault's result must be recognized by is_fault off its is_err tag")
    if (f.get("category"), f.get("auth_category"), f.get("code"), f.get("message"), f.get("results"), f.get("detail")) != (
        "server", "provider_error", "already_registered", "a provider is already active", [], {"existing": "dev"}
    ):
        bad.append(f"auth_fault must carry its parts unchanged: {f}")
    return bad


def _law_empty_registry():
    bad = []
    r = empty_registry()
    if r.get("provider") is not NOTHING:
        bad.append(f"empty_registry's provider field must be NOTHING: {r}")
    if is_fault(r):
        bad.append("an empty Registry must never be recognized as a fault")
    return bad


def _law_registered_provider():
    bad = []
    if registered_provider(empty_registry()) is not NOTHING:
        bad.append("registered_provider on an empty registry must be NOTHING")
    p = _provider()
    r = register_auth_provider(empty_registry(), p)
    if registered_provider(r) is not p:
        bad.append("registered_provider must return the active provider once one is registered")
    # No is_fault check on the absence: NOTHING is None, not a Fault dict, so it is outside is_fault's
    # domain (§12.1 keeps is_fault to dicts) and disjoint from the fault space by construction. The
    # absence is told apart by `is NOTHING`, already asserted above on the empty registry.
    return bad


def _law_validate_provider():
    bad = []
    p = _provider()
    if validate_provider(p) is not p:
        bad.append("a well-formed provider must be returned unchanged")
    # Each missing required field faults with invalid_provider naming the field.
    for field in ("name", "actor_recognizer", "resolve_actor", "test_token_generator", "fault_mapping"):
        broken = _provider()
        del broken[field]
        out = validate_provider(broken)
        if not is_fault(out):
            bad.append(f"a provider missing {field} must fault")
            continue
        if out.get("code") != "invalid_provider":
            bad.append(f"a malformed provider faults with code invalid_provider: {out.get('code')}")
        if field not in str(out.get("detail")):
            bad.append(f"the fault detail must name the missing field {field}: {out.get('detail')}")
        if (out.get("detail") != {"malformed_fields": [field]}
                or field not in out.get("message", "")):
            bad.append(f"invalid provider must identify the field to fix in its diagnostic: {out}")
    # A fault_mapping that dropped the required unauthenticated category is malformed (§2.5).
    out = validate_provider(_provider(fault_mapping={"forbidden": 403}))
    if not is_fault(out) or out.get("code") != "invalid_provider":
        bad.append(f"a fault_mapping without unauthenticated must fault invalid_provider: {out}")
    return bad


def _law_register_auth_provider():
    bad = []
    p = _provider()
    empty = empty_registry()
    r = register_auth_provider(empty, p)
    if is_fault(r):
        bad.append(f"registering into an empty registry must succeed: {r}")
    if r.get("provider") is not p:
        bad.append("a successful registration carries the provider")
    # Never mutates its argument.
    if empty.get("provider") is not NOTHING:
        bad.append("register_auth_provider must not mutate its registry argument")
    # Already registered.
    out = register_auth_provider(r, _provider(name="other"))
    if (not is_fault(out) or out.get("code") != "already_registered"
            or out.get("category") != "server" or out.get("detail") != {"existing": p["name"]}
            or "already active" not in out.get("message", "")):
        bad.append(f"registering a second provider must fault already_registered: {out}")
    # Malformed provider surfaces validate_provider's invalid_provider fault.
    out = register_auth_provider(empty_registry(), _provider(fault_mapping={"forbidden": 403}))
    if not is_fault(out) or out.get("code") != "invalid_provider":
        bad.append(f"registering a malformed provider must fault invalid_provider: {out}")
    return bad


def _law_authenticate():
    bad = []
    p = _provider()
    # A recognized, live token resolves to an Actor, returned unchanged.
    actor = authenticate(p, "tok:valid")
    if is_fault(actor) or actor != _ACTOR:
        bad.append(f"a valid token must resolve to its Actor: {actor}")
    with_set = _provider(actor_recognizer=frozenset({"tok:valid"}))
    try:
        if validate_provider(with_set) is not with_set or authenticate(with_set, "tok:valid") != _ACTOR:
            bad.append("a Set recognizer must admit a member")
        for token in ("garbage", [], None):
            if authenticate(with_set, token).get("code") != _MALFORMED_CODE:
                bad.append(f"a Set recognizer must reject nonmember {token!r}")
    except TypeError as error:
        bad.append(f"finite Set recognizer raised {error!s}")
    # A token that fails the recognizer is rejected before resolve_actor, as a recognizer-reject fault.
    out = authenticate(p, "garbage")
    if not is_fault(out):
        bad.append(f"a malformed token must be rejected as a fault: {out}")
    if out.get("code") != _MALFORMED_CODE:
        bad.append(f"the recognizer reject must carry code {_MALFORMED_CODE}: {out.get('code')}")
    if (out.get("category"), out.get("auth_category")) != ("client", "unauthenticated"):
        bad.append(f"the recognizer reject must be client and unauthenticated: {out}")
    # A recognized token that the resolver fails returns the resolver's fault unchanged.
    out = authenticate(p, "tok:revoked")
    if not is_fault(out) or out.get("auth_category") != "revoked":
        bad.append(f"a recognized token's resolution fault must be returned unchanged: {out}")
    return bad


def _law_fault_status():
    bad = []
    p = _provider()
    cases = {"unauthenticated": 401, "forbidden": 403, "conflict": 409}
    for category, status in cases.items():
        f = auth_fault("client", category, "x", "m", {})
        got = fault_status(p, f)
        if got != status:
            bad.append(f"fault_status for {category} must be {status}: {got}")
    # A provider that extends the mapping maps its own category.
    custom = _provider(fault_mapping={"unauthenticated": 401, "rate_limited": 429})
    got = fault_status(custom, auth_fault("client", "rate_limited", "x", "m", {}))
    if got != 429:
        bad.append(f"a provider's custom category must map through fault_mapping: {got}")
    return bad


def _law_expect_checkers():
    bad = []
    p = _provider()
    fault = auth_fault("client", "unauthenticated", "revoked", "m", {})
    reject = auth_fault("client", "unauthenticated", _MALFORMED_CODE, "m", {})
    reserved = auth_fault("server", "provider_error", "backend_down", "m", {})
    at_500 = _provider(expected_status_override={"revoked": 500, "missing": 500})
    rows = (
        (A._expect_actor, "valid", p, True, _ACTOR, True),
        (A._expect_actor, "valid", p, True, fault, False),
        (A._expect_gated_fault, "revoked", p, True, fault, True),
        (A._expect_gated_fault, "revoked", p, False, fault, False),
        (A._expect_gated_fault, "revoked", p, True, _ACTOR, False),
        (A._expect_gated_fault, "revoked", at_500, True, reserved, False),
        (A._expect_missing_fault, "missing", p, False, fault, True),
        (A._expect_missing_fault, "missing", p, True, _ACTOR, False),
        (A._expect_missing_fault, "missing", at_500, True, reserved, False),
        (A._expect_recognizer_reject, "malformed", p, False, reject, True),
        (A._expect_recognizer_reject, "malformed", p, True, reject, False),
        (A._expect_recognizer_reject, "malformed", p, False, fault, False),
        (A._expect_recognizer_reject, "malformed", p, False, _ACTOR, False),
    )
    for index, (checker, cls, provider, accepted, result, expected) in enumerate(rows):
        if checker(cls, provider, accepted, result) is not expected:
            bad.append(f"checker row {index} ({checker.__name__}) must be {expected}")
    return bad


def _law_authentication_honesty():
    bad = []
    p = _provider()
    out = authentication_honesty(p, {})
    if is_fault(out):
        bad.append(f"an honest provider must pass the honesty verifier unchanged: {out}")
    if out is not p:
        bad.append("the honesty verifier returns the provider unchanged on success")
    finite = _provider(actor_recognizer=frozenset(filter(_recognizer, _TOKENS.values())))
    if authentication_honesty(finite, {}) is not finite:
        bad.append("the honesty verifier must use finite Set membership")
    # A provider whose resolver hands an Actor back for a revoked token is dishonest at that class.
    def _lying_resolver(token):
        if token == "tok:revoked":
            return dict(_ACTOR)
        return _resolver(token)

    liar = _provider(resolve_actor=_lying_resolver)
    out = authentication_honesty(liar, {})
    if not is_fault(out):
        bad.append("a dishonest provider must fail the honesty verifier")
    elif "revoked" not in str(out.get("detail")):
        bad.append(f"the honesty fault must name every wrong class: {out.get('detail')}")
    return bad


def _law_resolve_actor_deterministic():
    bad = []
    p = _provider()
    # Two Actors or Faults with equal values agree.
    if resolve_actor_deterministic(p, "tok:valid") is not True:
        bad.append("a deterministic resolver must agree on a valid token")
    if resolve_actor_deterministic(p, "tok:revoked") is not True:
        bad.append("two equal Faults must agree")
    opaque_actor = object()
    if resolve_actor_deterministic(_provider(resolve_actor=lambda _: opaque_actor), "tok:opaque") is not True:
        bad.append("the same opaque Actor must retain its equality behavior")
    # A resolver that returns a different actor each call is not deterministic.
    seq = iter([{"user_id": "a"}, {"user_id": "b"}])

    def _flaky(token):
        return next(seq)

    if resolve_actor_deterministic(_provider(resolve_actor=_flaky), "tok:valid") is not False:
        bad.append("a non-deterministic resolver must be reported as not deterministic")
    from laws_ha_adjudicated import _fault

    for label, results in (
        ("different Fault categories", [_fault("expired"), _fault("revoked")]),
        ("different codes within one category", [_fault("expired", code="first"), _fault("expired", code="second")]),
        ("different details within one category", [{**_fault("expired"), "detail": {"x": 1}}, {**_fault("expired"), "detail": {"x": 2}}]),
        ("Actor and Fault", [{"user_id": "a"}, _fault("revoked")]),
    ):
        pair = iter(results)
        if resolve_actor_deterministic(_provider(resolve_actor=lambda _: next(pair)), "tok:revoked") is not False:
            bad.append(f"{label} must be reported as non-deterministic")
    shared = {**_fault("expired"), "detail": {"attempt": 0}}

    def _reuse(_):
        shared["detail"]["attempt"] += 1
        return shared

    if resolve_actor_deterministic(_provider(resolve_actor=_reuse), "tok:expired") is not False:
        bad.append("reused mutable fault hid a changed detail")
    return bad


_LAWS = {
    "exports": _law_exports,
    "auth_fault": _law_auth_fault,
    "empty_registry": _law_empty_registry,
    "registered_provider": _law_registered_provider,
    "validate_provider": _law_validate_provider,
    "register_auth_provider": _law_register_auth_provider,
    "authenticate": _law_authenticate,
    "fault_status": _law_fault_status,
    "expect_checkers": _law_expect_checkers,
    "authentication_honesty": _law_authentication_honesty,
    "resolve_actor_deterministic": _law_resolve_actor_deterministic,
}


def run():
    violations = {name: law() for name, law in _LAWS.items()}
    failed = {name: msgs for name, msgs in violations.items() if msgs}
    passed = len(_LAWS) - len(failed)
    for name, msgs in failed.items():
        print(f"FAIL HA-law [{name}]: {msgs}")
    print(f"HA laws: {passed} passed, {len(failed)} failed, {len(_LAWS)} total")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(run())
