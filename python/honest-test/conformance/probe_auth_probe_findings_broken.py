# scenario: auth_probe_findings reports observations that violate the mode contract
# inherits: hd=python/honest-test/honest-test.hd::auth_probe_findings -> feature=specs/features/honest-test.feature::auth_probe_findings reports observations that violate the mode contract

from honest_test.honesty import auth_probe_findings

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_PATH = Path(__file__).parents[2] / "honest-auth/conformance/laws_ha_adjudicated.py"
_SPEC = spec_from_file_location("laws_ha_adjudicated", _PATH)
_AUTH = module_from_spec(_SPEC)
_SPEC.loader.exec_module(_AUTH)


def probe_auth_probe_findings_broken():
    provider = _AUTH.provider()
    reserved_mapping = _AUTH.provider(mapping={**_AUTH.MAPPING, "provider_error": 500})
    reject = _AUTH._fault("unauthenticated", code="malformed_token")
    reserved = _AUTH._fault("provider_error", "server")
    unmapped = _AUTH._fault("rate_limited")
    untagged = {key: value for key, value in _AUTH._fault("revoked").items() if key != "auth_category"}
    cases = (
        ("malformed", "malformed", True, reject, 401),
        ("malformed", "malformed", False, _AUTH._fault("unauthenticated"), 401),
        ("valid", "valid", True, _AUTH._fault("revoked"), 401),
        ("revoked", "faulting", False, _AUTH._fault("revoked"), 401),
        ("expired", "faulting", True, {"user_id": "u1"}, 401),
        ("forged", "faulting", True, _AUTH._fault("forged"), 403),
        ("forged", "faulting", True, unmapped, 401),
        ("revoked", "faulting", True, untagged, 401),
        ("revoked", "faulting", True, reserved, 500),
        ("missing", "faulting", False, reserved, 500),
    )
    failures = []
    for token_class, mode, accepted, result, expected in cases:
        findings = auth_probe_findings(token_class, mode, accepted, result, provider, expected)
        classifications = [(item["kind"], item["code"]) for item in findings]
        if classifications != [("failure", "auth_honesty")]:
            failures.append(f"{token_class}: expected one auth_honesty failure, got {findings!r}")
        elif token_class not in findings[0]["message"]:
            failures.append(f"{token_class}: finding did not identify its token class: {findings[0]!r}")
    reserved_findings = auth_probe_findings("revoked", "faulting", True, reserved, reserved_mapping, 500)
    if [(item["kind"], item["code"]) for item in reserved_findings] != [("failure", "auth_honesty")]:
        failures.append(f"provider_error must fail even when the provider maps it to 500: {reserved_findings!r}")
    return failures


def run():
    failures = probe_auth_probe_findings_broken()
    for failure in failures:
        print(f"FAIL auth_probe_findings reports observations that violate the mode contract: {failure}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(run())
