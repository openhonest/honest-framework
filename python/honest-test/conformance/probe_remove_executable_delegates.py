# scenario: remove_executable removes one verified executable site or returns the refusal
# inherits: hd=python/honest-test/honest-test-removal.hd::remove_executable -> feature=specs/features/honest-test.feature::remove_executable removes one verified executable site or returns the refusal
"""honest-test conformance: remove_executable delegates to the verified removal or the refusal.

RED probe, written before production code. It imports the real function from the honest_test
package, the declared export, and calls it with data-defined rows. A row states its input in
full and the exact output it must produce. The probe returns failure strings and raises nothing.
The host Python parser and hashlib appear only as test-side controls and oracles; neither is the
function under test.
"""

import copy
import hashlib

from honest_test import remove_executable


def _sha(source):
    return hashlib.sha256(source).hexdigest()


def _ev(digest, start_byte, end_byte, text, site):
    return {"source_digest": digest, "start_byte": start_byte, "end_byte": end_byte, "text": text, "site": site}


_CASES = [
 {"name": "removable site returns a RemovedSource", "source": b'def f():\n    a = 1\n    b = 2\n',
  "evidence": _ev('cb57f42631b841a676ba83c7c84b72445565c795b106069a4e9011097cc51946', 13, 18, "a = 1", "statement_with_siblings"),
  "expect": {'source': b'def f():\n    \n    b = 2\n', 'start_byte': 13, 'end_byte': 18, 'original': 'a = 1', 'replacement': ''}},
 {"name": "sole statement returns a RemovedSource carrying pass", "source": b'if x:\n    return 1\n',
  "evidence": _ev('26c7c40ac1bb031fcd662fbe866f5beda8d29f0b0e9e7a62eeb9f9c575ea6791', 10, 18, "return 1", "sole_statement"),
  "expect": {'source': b'if x:\n    pass\n', 'start_byte': 10, 'end_byte': 18, 'original': 'return 1', 'replacement': 'pass'}},
 {"name": 'stale_digest', "source": b'a = 1\n', "evidence": _ev('0' * 64, 0, 5, 'a = 1', 'statement_with_siblings'),
  "expect": {'reason': 'stale_digest', 'detail': 'source digest cb78bd8a17f7b751fe0d4663366dcbc257204033ef7ddd64b1f2969573b5b2e2 does not match evidence digest 0000000000000000000000000000000000000000000000000000000000000000'}},
 {"name": 'invalid_range', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 7, 'a = 1', 'statement_with_siblings'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 0..7 does not address a source of 6 bytes'}},
 {"name": 'stale_text', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 2', 'statement_with_siblings'),
  "expect": {'reason': 'stale_text', 'detail': 'source bytes 0..5 do not match the evidence text'}},
 {"name": 'documentation_policy_pending', "source": b'def f():\n    """Doc."""\n    return 1\n', "evidence": _ev(_sha(b'def f():\n    """Doc."""\n    return 1\n'), 13, 23, '"""Doc."""', 'documentation'),
  "expect": {'reason': 'documentation_policy_pending', 'detail': 'documentation removal awaits scoped deletion evidence'}},
 {"name": 'unsupported_site', "source": b'a = 1; b = 2\n', "evidence": _ev(_sha(b'a = 1; b = 2\n'), 0, 5, 'a = 1', 'unsupported'),
  "expect": {'reason': 'unsupported_site', 'detail': 'semicolon-delimited statement is not removable'}},
 {"name": 'ambiguous_site', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 1', 'unresolved'),
  "expect": {'reason': 'ambiguous_site', 'detail': 'evidence does not resolve to one statement or one if-statement arm'}},
]


def probe_remove_executable_delegates():
    """remove_executable returns the RemovedSource for a verified removable site and the RemovalRefusal unchanged otherwise, adds no Mutant field, edits nothing and answers the same inputs the same way."""
    bad = []
    for case in _CASES:
        before = copy.deepcopy(case["evidence"])
        got = remove_executable(source=case["source"], evidence=case["evidence"])
        again = remove_executable(source=case["source"], evidence=case["evidence"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
        if again != got:
            bad.append(f"{case['name']}: a second call answered {again!r} after {got!r}")
        if case["evidence"] != before:
            bad.append(f"{case['name']}: the evidence record changed to {case['evidence']!r}")
        if isinstance(got, dict) and ("location" in got or "change_kind" in got):
            bad.append(f"{case['name']}: the answer carries Mutant fields {got!r}")
        if "reason" in case["expect"] and isinstance(got, dict) and "source" in got:
            bad.append(f"{case['name']}: a refusal carries an edited source {got!r}")
    return bad


def run():
    messages = probe_remove_executable_delegates()
    if messages:
        print(f"FAIL HTEST-probe [remove_executable_delegates]: {messages}")
    print(f"remove_executable_delegates: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
