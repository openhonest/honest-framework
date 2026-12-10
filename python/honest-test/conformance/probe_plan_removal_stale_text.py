# scenario: plan_removal refuses evidence text that differs from the source span
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses evidence text that differs from the source span
"""honest-test conformance: plan_removal refuses stale text.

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
 {"name": 'text differs in one character', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, 'a = 2', 'statement_with_siblings'),
  "expect": {'reason': 'stale_text', 'detail': 'source bytes 0..5 do not match the evidence text'}},
 {"name": 'text is the right characters in a different encoding length', "source": b"s = '\xc3\xa9'\n", "evidence": _ev(_sha(b"s = '\xc3\xa9'\n"), 5, 7, 'e', 'statement_with_siblings'),
  "expect": {'reason': 'stale_text', 'detail': 'source bytes 5..7 do not match the evidence text'}},
 {"name": 'text is empty for a nonempty span', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 5, '', 'statement_with_siblings'),
  "expect": {'reason': 'stale_text', 'detail': 'source bytes 0..5 do not match the evidence text'}},
 {"name": 'control: matching multi-byte text is planned', "source": b"s = '\xc3\xa9'\n", "evidence": _ev(_sha(b"s = '\xc3\xa9'\n"), 5, 7, 'é', 'statement_with_siblings'),
  "expect": {'start_byte': 5, 'end_byte': 7, 'original': 'é', 'replacement': ''}},
]


def probe_plan_removal_stale_text():
    """plan_removal refuses evidence text that differs from the UTF-8 span bytes with stale_text and its exact detail."""
    bad = []
    for case in _CASES:
        got = plan_removal(source=case["source"], evidence=case["evidence"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_plan_removal_stale_text()
    if messages:
        print(f"FAIL HTEST-probe [plan_removal_stale_text]: {messages}")
    print(f"plan_removal_stale_text: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
