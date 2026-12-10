# scenario: plan_removal verifies the evidence in fixed priority and decides the edit or the refusal
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal verifies the evidence in fixed priority and decides the edit or the refusal
"""honest-test conformance: plan_removal checks the evidence in fixed priority.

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
 {"name": 'all checks pass for a removable site', "source": b'def f():\n    a = 1\n    b = 2\n', "evidence": _ev(_sha(b'def f():\n    a = 1\n    b = 2\n'), 13, 18, 'a = 1', 'statement_with_siblings'),
  "expect": {'start_byte': 13, 'end_byte': 18, 'original': 'a = 1', 'replacement': ''}},
 {"name": 'all checks pass for a sole statement', "source": b'if x:\n    return 1\n', "evidence": _ev(_sha(b'if x:\n    return 1\n'), 10, 18, 'return 1', 'sole_statement'),
  "expect": {'start_byte': 10, 'end_byte': 18, 'original': 'return 1', 'replacement': 'pass'}},
 {"name": 'digest differs and the range, text and site are also bad', "source": b'a = 1\n', "evidence": _ev('0' * 64, 0, 9, 'b = 2', 'documentation'),
  "expect": {'reason': 'stale_digest', 'detail': 'source digest cb78bd8a17f7b751fe0d4663366dcbc257204033ef7ddd64b1f2969573b5b2e2 does not match evidence digest 0000000000000000000000000000000000000000000000000000000000000000'}},
 {"name": 'digest matches, the range and text are bad and the site is documentation', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 9, 'b = 2', 'documentation'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 0..9 does not address a source of 6 bytes'}},
 {"name": 'digest and range match, the text is bad and the site is documentation', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'b = 2', 'documentation'),
  "expect": {'reason': 'stale_text', 'detail': 'source bytes 0..5 do not match the evidence text'}},
 {"name": 'integrity holds and the site is documentation', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', 'documentation'),
  "expect": {'reason': 'documentation_policy_pending', 'detail': 'documentation removal awaits scoped deletion evidence'}},
 {"name": 'integrity holds and the site is unsupported', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', 'unsupported'),
  "expect": {'reason': 'unsupported_site', 'detail': 'semicolon-delimited statement is not removable'}},
 {"name": 'integrity holds and the site is unresolved', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', 'unresolved'),
  "expect": {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}},
]


def probe_plan_removal_priority():
    """plan_removal refuses at the earliest failing check in the order stale_digest, invalid_range, stale_text, site kind, and returns the RemovalPlan when every check passes."""
    bad = []
    for case in _CASES:
        got = plan_removal(source=case["source"], evidence=case["evidence"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_plan_removal_priority()
    if messages:
        print(f"FAIL HTEST-probe [plan_removal_priority]: {messages}")
    print(f"plan_removal_priority: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
