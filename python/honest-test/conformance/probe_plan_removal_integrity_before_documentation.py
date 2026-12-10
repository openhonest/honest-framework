# scenario: plan_removal refuses failed integrity before the documentation policy
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses failed integrity before the documentation policy
"""honest-test conformance: plan_removal runs integrity checks before the site-kind check.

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
 {"name": 'digest differs', "source": b'def f():\n    """Doc."""\n    return 1\n', "evidence": _ev('0' * 64, 13, 23, '"""Doc."""', 'documentation'),
  "expect": {'reason': 'stale_digest', 'detail': 'source digest ac4b4549a902aa062ba025ccc63c02e7309573a00770402ba9e4a5d83325b363 does not match evidence digest 0000000000000000000000000000000000000000000000000000000000000000'}},
 {"name": 'range beyond the source', "source": b'def f():\n    """Doc."""\n    return 1\n', "evidence": _ev(_sha(b'def f():\n    """Doc."""\n    return 1\n'), 13, 40, '"""Doc."""', 'documentation'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 13..40 does not address a source of 37 bytes'}},
 {"name": 'text differs', "source": b'def f():\n    """Doc."""\n    return 1\n', "evidence": _ev(_sha(b'def f():\n    """Doc."""\n    return 1\n'), 13, 23, '"""Other"""', 'documentation'),
  "expect": {'reason': 'stale_text', 'detail': 'source bytes 13..23 do not match the evidence text'}},
]


def probe_plan_removal_integrity_before_documentation():
    """plan_removal refuses a documentation site with stale_digest, invalid_range or stale_text when integrity fails, never with documentation_policy_pending."""
    bad = []
    for case in _CASES:
        got = plan_removal(source=case["source"], evidence=case["evidence"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_plan_removal_integrity_before_documentation()
    if messages:
        print(f"FAIL HTEST-probe [plan_removal_integrity_before_documentation]: {messages}")
    print(f"plan_removal_integrity_before_documentation: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
