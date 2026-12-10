# scenario: plan_removal trusts the parser-attested site kind without re-parsing
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal trusts the parser-attested site kind without re-parsing
"""honest-test conformance: plan_removal trusts the attested site kind.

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
 {"name": 'sibling statement attested as sole_statement', "source": b'def f():\n    a = 1\n    b = 2\n', "evidence": _ev(_sha(b'def f():\n    a = 1\n    b = 2\n'), 13, 18, 'a = 1', 'sole_statement'),
  "expect": {'start_byte': 13, 'end_byte': 18, 'original': 'a = 1', 'replacement': 'pass'}},
 {"name": 'sole statement attested as alternative_arm', "source": b'if x:\n    return 1\n', "evidence": _ev(_sha(b'if x:\n    return 1\n'), 10, 18, 'return 1', 'alternative_arm'),
  "expect": {'start_byte': 10, 'end_byte': 18, 'original': 'return 1', 'replacement': ''}},
]


def probe_plan_removal_trusts_site_kind():
    """plan_removal plans from the attested site kind alone, without re-parsing."""
    bad = []
    for case in _CASES:
        got = plan_removal(source=case["source"], evidence=case["evidence"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_plan_removal_trusts_site_kind()
    if messages:
        print(f"FAIL HTEST-probe [plan_removal_trusts_site_kind]: {messages}")
    print(f"plan_removal_trusts_site_kind: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
