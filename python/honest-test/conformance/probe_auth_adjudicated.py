"""honest-test synthetic controls for the adjudicated Auth contract (task_5aad8d8dd619).

The providers and the verdict table are honest-auth's, loaded by path, so both verifiers are
judged against one table. check(api) takes the functions under test.
"""

# inherits: hd=python/honest-test/honest-test.hd::run_auth_honesty_check -> feature=specs/features/honest-test.feature::run_auth_honesty_check reports a resolver provider_error under a 500 override
# inherits: hd=python/honest-test/honest-test.hd::test_auth_honesty -> feature=specs/features/honest-test.feature::test_auth_honesty probes a provider with each token class
# inherits: hd=python/honest-test/honest-test.hd::compute_expected_status -> feature=specs/features/honest-test.feature::compute_expected_status maps one token class to its expected HTTP status

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_PATH = Path(__file__).parents[2] / "honest-auth/conformance/laws_ha_adjudicated.py"
_SPEC = spec_from_file_location("laws_ha_adjudicated", _PATH)
_AUTH = module_from_spec(_SPEC)
_SPEC.loader.exec_module(_AUTH)


def _verdicts(api):
    out = []
    for name, provider, failing in _AUTH.verdict_table():
        findings = api.run_auth_honesty_check(provider, {})
        named = sorted(cls for cls in ("valid", "malformed", *_AUTH.FAILING)
                       for finding in findings if f" {cls} " in finding["message"])
        if named != failing or len(findings) != len(failing):
            out.append(f"{name}: expected {failing}, got {named}")
    return out


def _calls(api):
    out = []
    seen = []
    context = {"tenant": "t1"}
    provider = _AUTH.provider(seen=seen, rejects=("malformed", "missing"))
    api.run_auth_honesty_check(provider, context)
    generated = [(entry[1], entry[2] is context) for entry in seen if entry[0] == "generate"]
    order = ["valid", "malformed", "revoked", "expired", "missing", "forged"]
    if generated != [(cls, True) for cls in order]:
        out.append(f"generation order or context: {generated}")
    resolved = [entry[1] for entry in seen if entry[0] == "resolve"]
    if resolved != ["valid", "revoked", "expired", "forged"]:
        out.append(f"resolved tokens: {resolved}")
    if api.test_auth_honesty(provider, {}) != api.run_auth_honesty_check(provider, {}):
        out.append("test_auth_honesty differs from run_auth_honesty_check")
    try:
        api.test_auth_honesty(provider)
    except TypeError:
        pass
    else:
        out.append("test_auth_honesty accepted a call without context")
    return out


def _statuses(api):
    got = [api.compute_expected_status("malformed", {})]
    got += [api.compute_expected_status(cls, {}) for cls in _AUTH.FAILING]
    got += [api.compute_expected_status("revoked", {"revoked": 403})]
    return [] if got == [401] * 5 + [403] else [f"expected statuses: {got}"]


def check(api):
    out = []
    for part in (_statuses, _calls, _verdicts):
        try:
            out += part(api)
        except Exception as error:  # a control that cannot run is a failure, named
            out.append(f"{part.__name__} raised {type(error).__name__}: {error}")
    return out


def run():
    from types import SimpleNamespace

    from honest_test import honesty

    api = SimpleNamespace(**{name: getattr(honesty, name) for name in
                             ("run_auth_honesty_check", "test_auth_honesty", "compute_expected_status")})
    failures = check(api)
    for failure in failures:
        print(f"FAIL adjudicated auth honesty: {failure}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(run())
