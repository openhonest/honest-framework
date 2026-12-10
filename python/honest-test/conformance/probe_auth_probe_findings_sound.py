# scenario: auth_probe_findings accepts sound observations for each mode
# inherits: hd=python/honest-test/honest-test.hd::auth_probe_findings -> feature=specs/features/honest-test.feature::auth_probe_findings accepts sound observations for each mode

from honest_test.honesty import auth_probe_findings

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_PATH = Path(__file__).parents[2] / "honest-auth/conformance/laws_ha_adjudicated.py"
_SPEC = spec_from_file_location("laws_ha_adjudicated", _PATH)
_AUTH = module_from_spec(_SPEC)
_SPEC.loader.exec_module(_AUTH)


def probe_auth_probe_findings_sound():
    provider = _AUTH.provider()
    reject = _AUTH._fault("unauthenticated", code="malformed_token")
    cases = (
        ("valid", "valid", True, {"user_id": "u1"}, 401),
        ("malformed", "malformed", False, reject, 401),
        ("revoked", "faulting", True, _AUTH._fault("revoked"), 401),
        ("expired", "faulting", True, _AUTH._fault("forbidden"), 403),
        ("missing", "faulting", False, _AUTH._fault("unauthenticated"), 401),
    )
    failures = []
    for token_class, mode, accepted, result, expected in cases:
        findings = auth_probe_findings(token_class, mode, accepted, result, provider, expected)
        if findings != []:
            failures.append(f"{token_class}: got {findings!r}, expected no findings")
    return failures


def run():
    failures = probe_auth_probe_findings_sound()
    for failure in failures:
        print(f"FAIL auth_probe_findings accepts sound observations for each mode: {failure}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(run())
