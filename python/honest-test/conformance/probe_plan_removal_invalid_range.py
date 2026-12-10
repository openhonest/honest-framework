# scenario: plan_removal refuses a byte range that cannot address the source
# inherits: hd=python/honest-test/honest-test-removal.hd::plan_removal -> feature=specs/features/honest-test.feature::plan_removal refuses a byte range that cannot address the source
"""honest-test conformance: plan_removal refuses ranges that cannot address the source.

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
 {"name": 'negative start_byte', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), -1, 5, 'a = 1', 'statement_with_siblings'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range -1..5 does not address a source of 6 bytes'}},
 {"name": 'end_byte greater than the source length', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 7, 'a = 1', 'statement_with_siblings'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 0..7 does not address a source of 6 bytes'}},
 {"name": 'empty span', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 3, 3, '', 'statement_with_siblings'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 3..3 does not address a source of 6 bytes'}},
 {"name": 'empty span with text that would match the empty range', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 3, 3, 'a = 1', 'statement_with_siblings'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 3..3 does not address a source of 6 bytes'}},
 {"name": 'reversed span', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 5, 0, '', 'statement_with_siblings'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 5..0 does not address a source of 6 bytes'}},
 {"name": 'start_byte on a UTF-8 continuation byte', "source": b"s = '\xc3\xa9'\n", "evidence": _ev(_sha(b"s = '\xc3\xa9'\n"), 6, 8, "é'", 'statement_with_siblings'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 6..8 does not address a source of 9 bytes'}},
 {"name": 'end_byte on a UTF-8 continuation byte', "source": b"s = '\xc3\xa9'\n", "evidence": _ev(_sha(b"s = '\xc3\xa9'\n"), 0, 6, "s = 'é", 'statement_with_siblings'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 0..6 does not address a source of 9 bytes'}},
 {"name": 'start_byte on a continuation byte with text that does not match', "source": b"s = '\xc3\xa9'\n", "evidence": _ev(_sha(b"s = '\xc3\xa9'\n"), 6, 8, 'zz', 'statement_with_siblings'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 6..8 does not address a source of 9 bytes'}},
 {"name": 'end_byte on a continuation byte with text that does not match', "source": b"s = '\xc3\xa9'\n", "evidence": _ev(_sha(b"s = '\xc3\xa9'\n"), 0, 6, 'zz', 'statement_with_siblings'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 0..6 does not address a source of 9 bytes'}},
 {"name": 'end_byte one past the source length', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 5, 7, '\n', 'statement_with_siblings'),
  "expect": {'reason': 'invalid_range', 'detail': 'byte range 5..7 does not address a source of 6 bytes'}},
 {"name": 'control: span covering the whole two-byte character is a valid range', "source": b"s = '\xc3\xa9'\n", "evidence": _ev(_sha(b"s = '\xc3\xa9'\n"), 5, 7, 'é', 'statement_with_siblings'),
  "expect": {'start_byte': 5, 'end_byte': 7, 'original': 'é', 'replacement': ''}},
 {"name": 'control: end_byte equal to the source length is a valid end', "source": b'a = 1\n', "evidence": _ev(_sha(b'a = 1\n'), 0, 6, 'a = 1\n', 'statement_with_siblings'),
  "expect": {'start_byte': 0, 'end_byte': 6, 'original': 'a = 1\n', 'replacement': ''}},
]


def probe_plan_removal_invalid_range():
    """plan_removal refuses a negative start, an end past the source, an empty or reversed span and an offset on a UTF-8 continuation byte with invalid_range and its exact detail, whatever the evidence text holds, and accepts a span on character boundaries."""
    bad = []
    for case in _CASES:
        got = plan_removal(source=case["source"], evidence=case["evidence"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_plan_removal_invalid_range()
    if messages:
        print(f"FAIL HTEST-probe [plan_removal_invalid_range]: {messages}")
    print(f"plan_removal_invalid_range: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
