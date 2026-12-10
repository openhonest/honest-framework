# scenario: digest_source returns the declared digest of the empty source
# inherits: hd=python/honest-test/honest-test-removal.hd::digest_source -> feature=specs/features/honest-test.feature::digest_source returns the declared digest of the empty source
"""honest-test conformance: digest_source of the empty source.

RED probe, written before production code. It imports the real function from the honest_test
package, the declared export, and calls it with data-defined rows. A row states its input in
full and the exact output it must produce. The probe returns failure strings and raises nothing.
The host Python parser and hashlib appear only as test-side controls and oracles; neither is the
function under test.
"""

import hashlib

from honest_test.removal import digest_source



_CASES = [
 {"name": "the empty source", "given": {"source": b""}, "expect": 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'},
]


def probe_digest_source_empty():
    """digest_source of the empty source is the declared digest e3b0c442...b855."""
    bad = []
    for case in _CASES:
        got = digest_source(**case["given"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_digest_source_empty()
    if messages:
        print(f"FAIL HTEST-probe [digest_source_empty]: {messages}")
    print(f"digest_source_empty: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
