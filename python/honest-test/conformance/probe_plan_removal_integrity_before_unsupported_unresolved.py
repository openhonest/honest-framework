# scenario: plan_removal refuses failed integrity before an unsupported or unresolved site
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses failed integrity before an unsupported or unresolved site
"""honest-test conformance: plan_removal runs integrity checks before the unsupported and unresolved site checks.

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
 {"name": 'unsupported site with stale_digest', "source": b'a = 1\n', "evidence": _ev('0' * 64, 0, 5, 'a = 1', 'unsupported'),
  "expect": {'reason': 'stale_digest', 'detail': 'source digest cb78bd8a17f7b751fe0d4663366dcbc257204033ef7ddd64b1f2969573b5b2e2 does not match evidence digest 0000000000000000000000000000000000000000000000000000000000000000'}},
 {"name": 'unresolved site with stale_digest', "source": b'a = 1\n', "evidence": _ev('0' * 64, 0, 5, 'a = 1', 'unresolved'),
  "expect": {'reason': 'stale_digest', 'detail': 'source digest cb78bd8a17f7b751fe0d4663366dcbc257204033ef7ddd64b1f2969573b5b2e2 does not match evidence digest 0000000000000000000000000000000000000000000000000000000000000000'}},
 {"name": 'unsupported site with invalid_range', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 9, 'a = 1', 'unsupported'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 0..9 does not address a source of 6 bytes'}},
 {"name": 'unresolved site with invalid_range', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 9, 'a = 1', 'unresolved'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 0..9 does not address a source of 6 bytes'}},
 {"name": 'unsupported site with stale_text', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'b = 2', 'unsupported'),
  "expect": {'reason': 'stale_text', 'detail': 'source bytes 0..5 do not match the evidence text'}},
 {"name": 'unresolved site with stale_text', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'b = 2', 'unresolved'),
  "expect": {'reason': 'stale_text', 'detail': 'source bytes 0..5 do not match the evidence text'}},
]


def probe_plan_removal_integrity_before_unsupported_unresolved():
    """plan_removal refuses a failed integrity check before an unsupported or unresolved site, never with unsupported_site or ambiguous_site."""
    bad = []
    for case in _CASES:
        got = plan_removal(source=case["source"], evidence=case["evidence"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_plan_removal_integrity_before_unsupported_unresolved()
    if messages:
        print(f"FAIL HTEST-probe [plan_removal_integrity_before_unsupported_unresolved]: {messages}")
    print(f"plan_removal_integrity_before_unsupported_unresolved: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
