# scenario: digest_source returns the same lowercase digest for the same bytes
# inherits: hd=python/honest-test/honest-test-removal.hd::digest_source -> feature=specs/features/honest-test.feature::digest_source returns the same lowercase digest for the same bytes
"""honest-test conformance: digest_source is repeatable and lowercase.

RED probe, written before production code. It imports the real function from the honest_test
package, the declared export, and calls it with data-defined rows. A row states its input in
full and the exact output it must produce. The probe returns failure strings and raises nothing.
The host Python parser and hashlib appear only as test-side controls and oracles; neither is the
function under test.
"""

import hashlib

from honest_test.removal import digest_source



_CASES = [
 {"name": "a = 1 handed in twice", "first": b"a = 1\n", "second": b"a = 1\n", "expect": 'cb78bd8a17f7b751fe0d4663366dcbc257204033ef7ddd64b1f2969573b5b2e2'},
 {"name": "equal non-UTF-8 bytes built separately", "first": bytes([255, 254, 0]), "second": b"\xff\xfe\x00", "expect": 'ba778c0261008c8f71ae4061ad0162ffcbe63b52c91f89f236738131d1217ec7'},
]


def probe_digest_source_repeatable():
    """digest_source returns the same 64-character lowercase hexadecimal string for equal bytes, and that string is the SHA-256 digest."""
    bad = []
    for case in _CASES:
        one = digest_source(source=case["first"])
        two = digest_source(source=case["second"])
        if one != two:
            bad.append(f"{case['name']}: two calls answered {one!r} and {two!r}")
        if one != case["expect"]:
            bad.append(f"{case['name']}: got {one!r}, expected {case['expect']!r}")
        if not (isinstance(one, str) and len(one) == 64 and all(ch in "0123456789abcdef" for ch in one)):
            bad.append(f"{case['name']}: {one!r} is not 64 lowercase hexadecimal characters")
    return bad


def run():
    messages = probe_digest_source_repeatable()
    if messages:
        print(f"FAIL HTEST-probe [digest_source_repeatable]: {messages}")
    print(f"digest_source_repeatable: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
