# scenario: plan_removal refuses verified evidence for each non-removable site kind
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses verified evidence for each non-removable site kind
"""honest-test conformance: plan_removal refuses the three non-removable site kinds.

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
 {"name": 'documentation', "source": b'def f():\n    """Doc."""\n    return 1\n', "evidence": _ev(_sha(b'def f():\n    """Doc."""\n    return 1\n'), 13, 23, '"""Doc."""', 'documentation'),
  "expect": {'reason': 'documentation_policy_pending', 'detail': 'documentation removal awaits scoped deletion evidence'}},
 {"name": 'unsupported', "source": b'a = 1; b = 2\n', "evidence": _ev(_sha(b'a = 1; b = 2\n'), 0, 5, 'a = 1', 'unsupported'),
  "expect": {'reason': 'unsupported_site', 'detail': 'semicolon-delimited statement is not removable'}},
 {"name": 'unresolved', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', 'unresolved'),
  "expect": {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}},
]


def probe_plan_removal_non_removable():
    """plan_removal refuses verified evidence for documentation, unsupported and unresolved sites with the exact reason and detail and returns no RemovalPlan."""
    bad = []
    for case in _CASES:
        got = plan_removal(source=case["source"], evidence=case["evidence"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_plan_removal_non_removable()
    if messages:
        print(f"FAIL HTEST-probe [plan_removal_non_removable]: {messages}")
    print(f"plan_removal_non_removable: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
