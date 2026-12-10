# scenario: digest_source computes the SHA-256 digest that scopes parser evidence
# inherits: hd=python/honest-test/honest-test-removal.hd::digest_source -> feature=specs/features/honest-test.feature::digest_source computes the SHA-256 digest that scopes parser evidence
"""honest-test conformance: digest_source returns the exact SHA-256 digest.

RED probe, written before production code. It imports the real function from the honest_test
package, the declared export, and calls it with data-defined rows. A row states its input in
full and the exact output it must produce. The probe returns failure strings and raises nothing.
The host Python parser and hashlib appear only as test-side controls and oracles; neither is the
function under test.
"""

import hashlib

from honest_test.removal import digest_source



_CASES = [
 {"name": "digest of b''", "given": {"source": b''}, "expect": 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'},
 {"name": "digest of b'abc'", "given": {"source": b'abc'}, "expect": 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'},
 {"name": "digest of b'a = 1\\n'", "given": {"source": b'a = 1\n'}, "expect": 'cb78bd8a17f7b751fe0d4663366dcbc257204033ef7ddd64b1f2969573b5b2e2'},
 {"name": 'digest of b"s = \'\\xc3\\xa9\'\\n"', "given": {"source": b"s = '\xc3\xa9'\n"}, "expect": '3c49fd7d398df12397d73c4c1ec65972fb4753b253d0dd32ca4521e22b122d1c'},
 {"name": "digest of b'\\xff\\xfe\\x00'", "given": {"source": b'\xff\xfe\x00'}, "expect": 'ba778c0261008c8f71ae4061ad0162ffcbe63b52c91f89f236738131d1217ec7'},
 {"name": "digest of b'a = 1\\r\\nb = 2\\r\\n'", "given": {"source": b'a = 1\r\nb = 2\r\n'}, "expect": '21ee36e3e61ff2e1ef52acf4449e292da9f7ada92309e91c3ad64936ed31604e'},
 {"name": "digest of b'a = 1\\n'", "given": {"source": b'a = 1\n'}, "expect": 'cb78bd8a17f7b751fe0d4663366dcbc257204033ef7ddd64b1f2969573b5b2e2'},
]


def probe_digest_source_sha256():
    """digest_source returns the SHA-256 of the source bytes as 64 lowercase hexadecimal characters."""
    bad = []
    for case in _CASES:
        got = digest_source(**case["given"])
        if got != case["expect"]:
            bad.append(f"digest_source({case['given']}) -> {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_digest_source_sha256()
    if messages:
        print(f"FAIL HTEST-probe [digest_source_sha256]: {messages}")
    print(f"digest_source_sha256: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
