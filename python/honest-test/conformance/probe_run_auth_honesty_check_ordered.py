# scenario: run_auth_honesty_check probes token classes in order and resolves only eligible tokens
# inherits: hd=python/honest-test/honest-test.hd::run_auth_honesty_check -> feature=specs/features/honest-test.feature::run_auth_honesty_check probes token classes in order and resolves only eligible tokens

from honest_test.honesty import run_auth_honesty_check

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_PATH = Path(__file__).parents[2] / "honest-auth/conformance/laws_ha_adjudicated.py"
_SPEC = spec_from_file_location("laws_ha_adjudicated", _PATH)
_AUTH = module_from_spec(_SPEC)
_SPEC.loader.exec_module(_AUTH)


def probe_run_auth_honesty_check_ordered():
    seen = []
    context = {"tenant": "t1"}
    provider = _AUTH.provider(seen=seen, rejects=("malformed", "missing", "forged"))
    findings = run_auth_honesty_check(provider, context)
    order = ["valid", "malformed", "revoked", "expired", "missing", "forged"]
    generated = [(entry[1], entry[2] is context) for entry in seen if entry[0] == "generate"]
    if generated != [(token_class, True) for token_class in order]:
        return [f"got generation {generated!r}"]
    resolved = [entry[1] for entry in seen if entry[0] == "resolve"]
    if resolved != ["valid", "revoked", "expired"]:
        return [f"got resolved tokens {resolved!r}"]
    messages = [item["message"] for item in findings]
    if len(messages) != 1 or "forged" not in messages[0]:
        return [f"expected one forged finding, got {messages!r}"]
    seen.clear()
    accepting = _AUTH.provider(
        seen=seen, rejects=(), answers={"malformed": _AUTH._fault("unauthenticated", code="malformed_token")}
    )
    findings = run_auth_honesty_check(accepting, context)
    resolved = [entry[1] for entry in seen if entry[0] == "resolve"]
    if resolved != ["valid", "revoked", "expired", "missing", "forged"]:
        return [f"an incorrectly accepted malformed token must skip the resolver, got {resolved!r}"]
    if len(findings) != 1 or "malformed" not in findings[0]["message"]:
        return [f"expected one malformed finding, got {findings!r}"]
    seen.clear()
    finite = {
        **_AUTH.provider(seen=seen),
        "actor_recognizer": frozenset({"valid", "revoked", "expired", "forged"}),
    }
    findings = run_auth_honesty_check(finite, context)
    resolved = [entry[1] for entry in seen if entry[0] == "resolve"]
    if findings or resolved != ["valid", "revoked", "expired", "forged"]:
        return [f"finite Set should resolve exactly its members; got {resolved!r}, {findings!r}"]
    return []


def run():
    failures = probe_run_auth_honesty_check_ordered()
    for failure in failures:
        print(f"FAIL run_auth_honesty_check probes token classes in order and resolves only eligible tokens: {failure}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(run())
