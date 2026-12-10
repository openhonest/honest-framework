"""honest-test conformance: test_auth_honesty probes a provider with each token class.

Spec section 4.7, feature "test_auth_honesty probes a provider with each token class", .hd
test_auth_honesty. The providers are honest-auth's synthetic ones: plain records of pure functions.
"""

# inherits: hd=python/honest-test/honest-test.hd::test_auth_honesty -> feature=specs/features/honest-test.feature::test_auth_honesty probes a provider with each token class

from honest_test import test_auth_honesty

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_PATH = Path(__file__).parents[2] / "honest-auth/conformance/laws_ha_adjudicated.py"
_SPEC = spec_from_file_location("laws_ha_adjudicated", _PATH)
_AUTH = module_from_spec(_SPEC)
_SPEC.loader.exec_module(_AUTH)


def probe_test_auth_honesty():
    bad = []
    sound = test_auth_honesty(_AUTH.provider(), {})
    if sound != []:
        bad.append(f"a sound provider should yield no finding, got {sound!r}")
    broken = test_auth_honesty(_AUTH.provider(answers={"malformed": _AUTH._fault("unauthenticated")}, rejects=()), {})
    if [(item["kind"], item["code"]) for item in broken] != [("failure", "auth_honesty")]:
        bad.append(f"a provider that accepts a malformed token should yield one failure, got {broken!r}")
    return bad


def run():
    messages = probe_test_auth_honesty()
    for message in messages:
        print(f"FAIL HT-probe [test_auth_honesty]: {message}")
    print(f"test_auth_honesty: {'passed' if not messages else f'{len(messages)} failed'}")
    return 0 if not messages else 1


if __name__ == "__main__":
    raise SystemExit(run())
