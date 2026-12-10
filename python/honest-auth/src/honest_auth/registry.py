"""Registration and the value registry (honest-auth-architecture.md §3). The registry is a value a
run threads, not module state: empty_registry seeds it, register_auth_provider returns a new one
carrying the provider, and registered_provider reads the active provider back. validate_provider
checks a provider is well-formed before it is admitted. Pure throughout: no world, no mutation of an
argument — two runs never collide (the honest-gherkin step-registry pattern).

The single-use helpers each declared function needs nest inside it, so the module's column-0
functions are exactly the four the .hd declares.
"""

from honest_type import is_fault

from honest_auth._util import _pick
from honest_auth.types import (
    FIXED_STATUSES,
    NOTHING,
    OVERRIDE_CLASSES,
    PROVIDER_ERROR,
    REQUIRED_CATEGORIES,
    REQUIRED_FIELDS,
    auth_fault,
)


# inherits: hd=python/honest-auth/honest-auth.hd::empty_registry -> feature=specs/features/honest-auth.feature::empty_registry returns a fresh Registry with no provider -> test=python/honest-auth/conformance/laws_ha.py::_law_empty_registry
# hd: empty_registry
def empty_registry():
    """Return a fresh Registry with no provider — its provider field is NOTHING (§3). The seed
    register_auth_provider extends. Pure: it takes nothing and reads no world."""
    return {"provider": NOTHING}


# inherits: hd=python/honest-auth/honest-auth.hd::registered_provider -> feature=specs/features/honest-auth.feature::registered_provider returns the registry's active provider or NOTHING -> test=python/honest-auth/conformance/laws_ha.py::_law_registered_provider
# hd: registered_provider
def registered_provider(registry):
    """Return the registry's active provider, or NOTHING when none is registered (§3, §3.2). Having
    no provider is a valid bounded absence, not a failure, so the empty case is NOTHING: it carries no
    is_err tag and is never recognized by is_fault. Pure: a field read, no world, no fault."""
    return registry["provider"]


# inherits: hd=python/honest-auth/honest-auth.hd::validate_provider -> feature=specs/features/honest-auth.feature::validate_provider rejects a missing field, a reserved key or an unknown override key -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::_validate
# hd: validate_provider
def validate_provider(provider):
    """Check a provider is well-formed before it is registered (§3, §9.1). It confirms the provider
    supplies all seven AuthProvider fields, that fault_mapping holds the four required keys, maps
    unauthenticated to 401 and does not declare provider_error, and that expected_status_override names only the classes it may
    (§2.5, §2.7). It returns the provider unchanged when well-formed, or an
    auth_fault with code invalid_provider whose detail names the malformed fields (§3). Pure: it
    builds no registry, performs no I/O and reads no world."""

    # inherits: hd=python/honest-auth/honest-auth.hd::_mapping_problems -> feature=specs/features/honest-auth.feature::_mapping_problems reports missing reserved and incorrect mapping keys -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::check
    # hd: _mapping_problems
    def _mapping_problems():
        # Read only when fault_mapping is present — an absent mapping is already a missing field, and
        # defaulting the read would file a missing mapping under a present one (P16).
        return _pick(
            "fault_mapping" in provider,
            lambda: list(filter(lambda key: key not in provider["fault_mapping"], REQUIRED_CATEGORIES))
            + list(filter(lambda key: key == PROVIDER_ERROR, provider["fault_mapping"]))
            # An absent key is already reported above, so only a present one is compared.
            + list(filter(
                lambda key: key in provider["fault_mapping"] and provider["fault_mapping"][key] != FIXED_STATUSES[key],
                FIXED_STATUSES,
            )),
            lambda: [],
        )

    # inherits: hd=python/honest-auth/honest-auth.hd::_override_problems -> feature=specs/features/honest-auth.feature::_override_problems reports an unsupported token class override -> test=python/honest-auth/conformance/laws_ha_adjudicated.py::_validate
    # hd: _override_problems
    def _override_problems():
        return _pick(
            "expected_status_override" in provider,
            lambda: list(filter(lambda key: key not in OVERRIDE_CLASSES, provider["expected_status_override"])),
            lambda: [],
        )

    missing = list(filter(lambda field: field not in provider, REQUIRED_FIELDS))
    problems = missing + _mapping_problems() + _override_problems()
    return _pick(
        not problems,
        lambda: provider,
        lambda: auth_fault(
            "server",
            PROVIDER_ERROR,
            "invalid_provider",
            f"provider is malformed; fix these fields: {problems}",
            {"malformed_fields": problems},
        ),
    )


# inherits: hd=python/honest-auth/honest-auth.hd::register_auth_provider -> feature=specs/features/honest-auth.feature::register_auth_provider returns a new Registry on success -> test=python/honest-auth/conformance/laws_ha.py::_law_register_auth_provider
# hd: register_auth_provider
def register_auth_provider(registry, provider):
    """Register the single active provider, returning a new Registry carrying it on success or an
    auth_fault on failure, recognized by is_fault — no envelope (§3). It faults already_registered
    when the registry already holds a provider, since exactly one provider is active per application,
    and invalid_provider — via validate_provider — when the provider is malformed. It never mutates
    its argument. Pure: it reads no world; registration happens at application startup."""

    # inherits: hd=python/honest-auth/honest-auth.hd::_register_validated -> feature=specs/features/honest-auth.feature::_register_validated admits only a validated provider to an empty registry -> test=python/honest-auth/conformance/laws_ha.py::_law_register_auth_provider
    # hd: _register_validated
    def _register_validated():
        # Admit a provider into a fresh registry once the registry is known empty: validate it, and
        # return the validation fault unchanged if malformed, or a new Registry carrying it if
        # well-formed (§3). The new dict is why registration never mutates its argument.
        validated = validate_provider(provider)
        return _pick(
            is_fault(validated),
            lambda: validated,
            lambda: {"provider": provider},
        )

    return _pick(
        registered_provider(registry) is NOTHING,
        _register_validated,
        lambda: auth_fault(
            "server",
            PROVIDER_ERROR,
            "already_registered",
            "a provider is already active; exactly one provider is active per application",
            {"existing": registered_provider(registry)["name"]},
        ),
    )
