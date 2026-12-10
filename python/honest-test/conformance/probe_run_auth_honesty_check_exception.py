# scenario: run_auth_honesty_check propagates unexpected callback errors
# inherits: hd=python/honest-test/honest-test.hd::run_auth_honesty_check -> feature=specs/features/honest-test.feature::run_auth_honesty_check propagates unexpected callback errors

from honest_test.honesty import run_auth_honesty_check

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_PATH = Path(__file__).parents[2] / "honest-auth/conformance/laws_ha_adjudicated.py"
_SPEC = spec_from_file_location("laws_ha_adjudicated", _PATH)
_AUTH = module_from_spec(_SPEC)
_SPEC.loader.exec_module(_AUTH)


def probe_run_auth_honesty_check_exception():
    error = RuntimeError("provider recognizer failed")

    def recognize(token):
        raise error

    provider = {**_AUTH.provider(), "actor_recognizer": recognize}
    try:
        run_auth_honesty_check(provider, {})
    except RuntimeError as raised:
        return [] if raised is error else ["the original callback error was replaced"]
    return ["the recognizer's RuntimeError did not propagate"]


def run():
    failures = probe_run_auth_honesty_check_exception()
    for failure in failures:
        print(f"FAIL run_auth_honesty_check propagates unexpected callback errors: {failure}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(run())
