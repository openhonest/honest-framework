"""Synthetic controls for the adjudicated Auth contract (msg_868450d6fbf3, task_5aad8d8dd619).

Every provider is a plain record of real pure functions. No provider is contacted and nothing is
patched. check(api) takes the module under test, so the same controls judge any implementation.
"""

# inherits: hd=python/honest-auth/honest-auth.hd::validate_provider -> feature=specs/features/honest-auth.feature::validate_provider rejects a missing field, a reserved key or an unknown override key
# inherits: hd=python/honest-auth/honest-auth.hd::authenticate -> feature=specs/features/honest-auth.feature::authenticate replaces a non-Actor non-Fault return with a contract violation
# inherits: hd=python/honest-auth/honest-auth.hd::fault_status -> feature=specs/features/honest-auth.feature::fault_status answers 500 for provider_error
# inherits: hd=python/honest-auth/honest-auth.hd::authentication_honesty -> feature=specs/features/honest-auth.feature::authentication_honesty fails a class that returns provider_error

MAPPING = {"unauthenticated": 401, "expired": 401, "revoked": 401, "forged": 401, "forbidden": 403}
FAILING = ("revoked", "expired", "missing", "forged")


def _fault(auth_category, category="client", code="synthetic"):
    return {"is_err": True, "code": code, "message": "synthetic", "category": category,
            "results": [], "detail": {}, "auth_category": auth_category}


def provider(answers=None, override=None, mapping=None, rejects=("malformed",), contract=None, seen=None):
    """A synthetic provider whose token is its class name. answers replaces a class's resolver value."""
    table = {"valid": {"user_id": "u1"}, "revoked": _fault("revoked"), "expired": _fault("expired"),
             "missing": _fault("unauthenticated"), "forged": _fault("forged"), **(answers or {})}
    log = [] if seen is None else seen

    def resolve(token):
        log.append(("resolve", token))
        return table[token]

    def generate(token_class, context):
        log.append(("generate", token_class, context))
        return token_class

    return {"name": "synthetic", "actor_recognizer": lambda token: token not in rejects,
            "resolve_actor": resolve, "test_token_generator": generate,
            "fault_mapping": MAPPING if mapping is None else mapping,
            "actor_contract": contract or (lambda value: "user_id" in value),
            "expected_status_override": {} if override is None else override}


def _shape(value):
    if not isinstance(value, dict):
        return value
    return (value.get("code"), value.get("category"), value.get("auth_category"))


def _wrong(result):
    return result.get("detail", {}).get("wrong_classes") if isinstance(result, dict) else None


def verdict_table():
    """(name, provider, classes that must fail). Shared with the honest-test controls."""
    rows = [("sound", provider(), []),
            ("valid returns a Fault", provider(answers={"valid": _fault("provider_error", "server")}), ["valid"]),
            ("missing rejected by recognizer", provider(rejects=("malformed", "missing")), []),
            ("revoked overridden to 403", provider(answers={"revoked": _fault("forbidden")}, override={"revoked": 403}), []),
            ("revoked at 403 without override", provider(answers={"revoked": _fault("forbidden")}), ["revoked"]),
            ("malformed accepted", provider(answers={"malformed": _fault("unauthenticated")}, rejects=()), ["malformed"])]
    for cls in ("revoked", "expired", "forged"):
        rows.append((f"{cls} rejected by recognizer", provider(rejects=("malformed", cls)), [cls]))
    for cls in FAILING:
        own = _fault("provider_error", "server", "backend_down")
        rows.append((f"{cls}: resolver provider_error, 500 override", provider(answers={cls: own}, override={cls: 500}), [cls]))
        rows.append((f"{cls}: contract violation, 500 override", provider(answers={cls: {"ok": 1}}, override={cls: 500}), [cls]))
    rows.append(("reserved category mapped by an unvalidated provider",
                 provider(answers={"revoked": _fault("provider_error", "server", "backend_down")},
                          override={"revoked": 500}, mapping={**MAPPING, "provider_error": 500}),
                 ["revoked"]))
    return rows


def _validate(api):
    out = []
    refusal = ("invalid_provider", "server", "provider_error")
    good = provider()
    if api.validate_provider(good) is not good:
        out.append("a seven-field provider was not returned unchanged")
    def uncalled(*args):
        raise AssertionError("validation executed a provider callable")

    edge = {
        **good, "actor_recognizer": uncalled, "actor_contract": uncalled,
        "resolve_actor": uncalled, "test_token_generator": uncalled,
        "fault_mapping": {**MAPPING, "minimum": 400, "maximum": 599},
    }
    if api.validate_provider(edge) is not edge:
        out.append("validation refused valid failure-status range endpoints")
    broken = [(f"without {key}", {k: v for k, v in good.items() if k != key}) for key in good]
    broken += [(f"mapping without {key}", provider(mapping={k: v for k, v in MAPPING.items() if k != key}))
               for key in ("unauthenticated", "expired", "revoked", "forged")]
    broken += [("mapping declares provider_error", provider(mapping={**MAPPING, "provider_error": 500}))]
    broken += [(f"override key {key}", provider(override={key: 401})) for key in ("valid", "malformed", "typo")]
    broken += [(f"not a provider record: {value!r}", value) for value in (None, [], "provider")]
    for field, value in (
        ("name", " "), ("name", 10), ("actor_recognizer", None),
        ("resolve_actor", "resolve"), ("actor_contract", True), ("test_token_generator", []),
        ("fault_mapping", []), ("fault_mapping", {**MAPPING, 1: 500}), ("expected_status_override", None),
        ("fault_mapping", {**MAPPING, "custom": 399}), ("fault_mapping", {**MAPPING, "custom": "500"}),
        ("expected_status_override", {"expired": 600}), ("expected_status_override", {"expired": True}),
    ):
        broken.append((field, {**good, field: value}))
    for name, candidate in broken:
        try:
            validated = api.validate_provider(candidate)
            got = _shape(validated)
        except TypeError as error:
            out.append(f"validate_provider {name} raised {error!s}")
            continue
        if got != refusal:
            out.append(f"validate_provider {name}: {str(got)[:80]}")
        elif not isinstance(candidate, dict) and validated["detail"] != {"malformed_fields": ["provider"]}:
            out.append(f"invalid provider record did not name the provider field: {validated!r}")
    return out


# inherits: hd=python/honest-auth/honest-auth.hd::validate_provider -> feature=specs/features/honest-auth.feature::validate_provider rejects unauthenticated mapped to anything but 401
def _unauthenticated_status(api):
    out = []
    for status in (403, 500, 200, 400, "401", None):
        candidate = provider(mapping={**MAPPING, "unauthenticated": status})
        got = _shape(api.validate_provider(candidate))
        if got != ("invalid_provider", "server", "provider_error"):
            out.append(f"unauthenticated={status!r} was not rejected")
    for key in ("expired", "revoked", "forged"):
        candidate = provider(mapping={**MAPPING, key: 403}, override={key: 403})
        if api.validate_provider(candidate) is not candidate:
            out.append(f"{key} mapped to 403 must still register")
    candidate = provider(override={"missing": 403})
    if api.validate_provider(candidate) is not candidate:
        out.append("missing must be accepted as an override key")
    return out


def _authenticate(api):
    out = []
    seen = []
    got = api.authenticate(provider(seen=seen), "malformed")
    if (_shape(got) != ("malformed_token", "client", "unauthenticated") or seen
            or got.get("detail") != {"token_class": "malformed"}
            or "actor_recognizer" not in got.get("message", "")):
        out.append(f"recognizer rejection: {got}, resolver calls {seen}")
    violation = ("provider_contract_violation", "server", "provider_error")
    for value in (None, "", [], {}, {"ok": 1}, {"err": 1}):
        got = _shape(api.authenticate(provider(answers={"valid": value}, contract=lambda _: True), "valid"))
        if got != violation:
            out.append(f"resolver returned {value!r}: {str(got)[:80]}")
    got = api.authenticate(provider(contract=lambda _: False), "valid")
    if (_shape(got) != violation or got.get("detail") != {"provider": "synthetic"}
            or "fix the provider's resolver" not in got.get("message", "")):
        out.append(f"actor_contract refused: {str(got)[:80]}")
    own = _fault("provider_error", "server", "backend_down")
    if api.authenticate(provider(answers={"valid": own}), "valid") is not own:
        out.append("a resolver fault was not returned unchanged")
    return out


def _status(api):
    try:
        got = api.fault_status(provider(), _fault("provider_error", "server"))
    except KeyError as missing:
        got = f"KeyError {missing}"
    return [] if got == 500 else [f"fault_status provider_error: {got}"]


def _honesty(api):
    out = []
    for name, candidate, failing in verdict_table():
        result = api.authentication_honesty(candidate, {})
        if not failing:
            if result is not candidate:
                out.append(f"authentication_honesty {name}: expected pass, wrong={_wrong(result)}")
        elif (_shape(result) != ("dishonest_provider", "server", "provider_error")
              or sorted(_wrong(result)) != failing
              or any(cls not in result.get("message", "") for cls in failing)):
            out.append(f"authentication_honesty {name}: expected {failing}, wrong={_wrong(result)}")
    return out


def _schema(_api):
    from typing import AbstractSet, Callable, get_type_hints

    from honest_auth.types import AuthProvider, Fault, Registry

    recognizer_type = get_type_hints(AuthProvider)["actor_recognizer"]
    type_errors = []
    if recognizer_type != (AbstractSet[str | None] | Callable[[str | None], bool]):
        type_errors.append(f"AuthProvider.actor_recognizer must describe a Set or predicate; got {recognizer_type!r}")
    return type_errors + [
        f"{shape.__name__}: expected required fields {expected!r}, got {shape.__required_keys__!r}"
        for shape, expected in (
            (Fault, {"is_err", "category", "code", "message", "results", "detail", "auth_category"}),
            (AuthProvider, {"name", "actor_recognizer", "resolve_actor", "test_token_generator",
                            "fault_mapping", "actor_contract", "expected_status_override"}),
            (Registry, {"provider"}),
        )
        if shape.__required_keys__ != expected
    ]


def check(api):
    out = []
    for part in (_validate, _unauthenticated_status, _authenticate, _status, _honesty, _schema):
        try:
            out += part(api)
        except Exception as error:  # a control that cannot run is a failure, named
            out.append(f"{part.__name__} raised {type(error).__name__}: {error}")
    return out


def run():
    from importlib import import_module
    from types import SimpleNamespace

    # the package re-exports names that shadow its submodules, so each module is read by its path
    names = {"validate_provider": "registry", "authenticate": "authenticate",
             "fault_status": "authenticate", "authentication_honesty": "honesty"}
    api = SimpleNamespace(**{name: getattr(import_module(f"honest_auth.{module}"), name) for name, module in names.items()})
    failures = check(api)
    for failure in failures:
        print(f"FAIL adjudicated Auth: {failure}")
    print(f"adjudicated Auth controls: {len(failures)} failed")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(run())
