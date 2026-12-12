"""The honest-auth data dictionary and its two foundations: the absence sentinel, and the single
place a fault is built (honest-auth-architecture.md §2, §3).

honest-auth owns three record shapes — the AuthProvider plugin contract, the Registry value, and the
Fault — and no class: each is a TypedDict, data with no behaviour attached (§2). A fault is a bare
union arm (value | Fault), recognized by honest-type's is_fault off the reserved is_err tag, never
raised and never wrapped in an ok/err envelope (§2). auth_fault is the one constructor that assembles
one, so is_err is set in exactly one place.
"""

from typing import AbstractSet, Callable, TypedDict

# None is the framework's idiomatic null for a declared absence (honest-type-architecture.md §5.6,
# the Language Mapping table) — the same NOTHING = None that honest-test and honest-check define. It is
# the bounded absence a lookup yields when no provider is registered (§3.2); it carries no is_err tag,
# so honest-type's is_fault never recognizes it, keeping the absence disjoint from a Fault.
NOTHING = None

# The code authenticate stamps on a token that fails actor_recognizer, before resolve_actor runs
# (§2.2, §2.4). _expect_recognizer_reject keys on it to tell a recognizer reject from a resolution
# fault, so the two live in one place rather than drifting between stamp site and check site (§4.7).
MALFORMED_CODE = "malformed_token"

# The seven fields every AuthProvider must supply, checked by validate_provider before registration
# (§2, §9.1). Named once here so the contract and its check read the same list.
REQUIRED_FIELDS = (
    "name", "actor_recognizer", "resolve_actor", "test_token_generator", "fault_mapping",
    "actor_contract", "expected_status_override",
)

# The auth_category keys every provider's fault_mapping must hold, whatever others it adds (§2.5).
REQUIRED_CATEGORIES = ("unauthenticated", "expired", "revoked", "forged")

# The framework's own auth_category: the provider or its registration broke the contract. It always
# answers 500, no provider declares it, and no token class can expect it (§2.5, §4.7).
PROVIDER_ERROR = "provider_error"
PROVIDER_ERROR_STATUS = 500

# The one required key whose value is fixed: a recognizer rejection answers 401 (§2.5).
FIXED_STATUSES = {"unauthenticated": 401}

# The token classes expected_status_override may name (§2.7), and the status of a class it omits.
OVERRIDE_CLASSES = ("revoked", "expired", "missing", "forged")
DEFAULT_STATUS = 401


class Fault(TypedDict):
    """An AuthFault — the failure an authentication function returns as a bare union arm (§2). is_err
    is the reserved boolean tag, always true, the mark is_fault reads to tell the fault arm from the
    value arm. category is client or server. code is the specific reason. message is the human
    sentence. results is empty. detail is the structured context. auth_category is why authentication
    failed."""

    is_err: bool
    category: str
    code: str
    message: str
    results: list
    detail: dict
    auth_category: str


class AuthProvider(TypedDict):
    """The plugin contract every authentication implementation satisfies, a record of callables with
    no methods and no class (§2). honest-auth holds this record and composes its callables; it never
    constructs a provider, and only the provider's resolve_actor performs I/O, at the application's
    request boundary (§2.3)."""

    name: str
    actor_recognizer: AbstractSet[str | None] | Callable[[str | None], bool]
    resolve_actor: Callable
    test_token_generator: Callable
    fault_mapping: dict
    actor_contract: Callable
    expected_status_override: dict


class Registry(TypedDict):
    """The authentication registry, a value threaded through the application rather than module state
    (§3). Exactly one provider is active per application instance, so it carries a single optional
    provider: an AuthProvider once one is registered, NOTHING before any is (§3, §3.2)."""

    provider: object


# inherits: hd=python/honest-auth/honest-auth.hd::auth_fault -> feature=specs/features/honest-auth.feature::auth_fault builds one AuthFault record from its parts -> test=python/honest-auth/conformance/laws_ha.py::_law_auth_fault
# hd: auth_fault
def auth_fault(category, auth_category, code, message, detail) -> Fault:
    """Build one AuthFault record from its parts — the single place honest-auth assembles a fault
    (§2). It sets is_err true and results empty, carried by the return as a bare union arm and
    recognized by is_fault, never raised and never wrapped in an envelope (§2). Pure: it reads no
    world."""
    return {
        "is_err": True,
        "code": code,
        "message": message,
        "category": category,
        "results": [],
        "detail": detail,
        "auth_category": auth_category,
    }
