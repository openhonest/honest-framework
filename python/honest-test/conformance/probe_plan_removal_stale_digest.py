# scenario: plan_removal refuses a stale source digest with its exact detail
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses a stale source digest with its exact detail
"""honest-test conformance: plan_removal refuses a stale digest first.

RED probe, written before production code. It imports the real function from the honest_test
package, the declared export, and calls it with data-defined rows. A row states its input in
full and the exact output it must produce. The probe returns failure strings and raises nothing.
The host Python parser and hashlib appear only as test-side controls and oracles; neither is the
function under test.
"""

import hashlib

from honest_test.removal import plan_removal


def _sha(source):
    return hashlib.sha256(source).hexdigest()


def _ev(digest, start_byte, end_byte, text, site):
    return {"source_digest": digest, "start_byte": start_byte, "end_byte": end_byte, "text": text, "site": site}


_CASES = [
 {"name": 'empty source, zero digest, range beyond the source', "source": b'', "evidence": _ev('0' * 64, 0, 1, 'a', 'statement_with_siblings'),
  "expect": {'reason': 'stale_digest', 'detail': 'source digest e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 does not match evidence digest 0000000000000000000000000000000000000000000000000000000000000000'}},
 {"name": 'one differing digest character', "source": b'a = 1\n', "evidence": _ev('cb78bd8a17f7b751fe0d4663366dcbc257204033ef7ddd64b1f2969573b5b2e0', 0, 5, 'a = 1', 'statement_with_siblings'),
  "expect": {'reason': 'stale_digest', 'detail': 'source digest cb78bd8a17f7b751fe0d4663366dcbc257204033ef7ddd64b1f2969573b5b2e2 does not match evidence digest cb78bd8a17f7b751fe0d4663366dcbc257204033ef7ddd64b1f2969573b5b2e0'}},
]


def probe_plan_removal_stale_digest():
    """plan_removal refuses a digest that differs from digest_source of the source with stale_digest and its exact detail, before any range or text check."""
    bad = []
    for case in _CASES:
        got = plan_removal(source=case["source"], evidence=case["evidence"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_plan_removal_stale_digest()
    if messages:
        print(f"FAIL HTEST-probe [plan_removal_stale_digest]: {messages}")
    print(f"plan_removal_stale_digest: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
