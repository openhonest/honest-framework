# scenario: splice_removal applies one verified plan and preserves every byte outside the span
# inherits: hd=python/honest-test/honest-test-removal.hd::splice_removal -> feature=specs/features/honest-test.feature::splice_removal applies one verified plan and preserves every byte outside the span
"""honest-test conformance: splice_removal preserves every byte outside the span exactly.

RED probe, written before production code. It imports the real function from the honest_test
package, the declared export, and calls it with data-defined rows. A row states its input in
full and the exact output it must produce. The probe returns failure strings and raises nothing.
The host Python parser and hashlib appear only as test-side controls and oracles; neither is the
function under test.
"""

import copy

from honest_test.removal import splice_removal



_CASES = [
 {"name": 'replacement empty between multi-byte characters', "source": b"caf\xc3\xa9 = 1\r\n\tx = '\xc3\xa9'  \r\n\xe2\x82\xac end", "plan": {'start_byte': 12, 'end_byte': 20, 'original': "x = 'é'", 'replacement': ''},
  "expect": {'source': b'caf\xc3\xa9 = 1\r\n\t  \r\n\xe2\x82\xac end', 'start_byte': 12, 'end_byte': 20, 'original': "x = 'é'", 'replacement': ''}},
 {"name": 'replacement pass keeps CRLF, tab, trailing spaces and a trailing multi-byte character', "source": b"caf\xc3\xa9 = 1\r\n\tx = '\xc3\xa9'  \r\n\xe2\x82\xac end", "plan": {'start_byte': 12, 'end_byte': 20, 'original': "x = 'é'", 'replacement': 'pass'},
  "expect": {'source': b'caf\xc3\xa9 = 1\r\n\tpass  \r\n\xe2\x82\xac end', 'start_byte': 12, 'end_byte': 20, 'original': "x = 'é'", 'replacement': 'pass'}},
 {"name": 'span at the start of the source', "source": b'a = 1\n', "plan": {'start_byte': 0, 'end_byte': 5, 'original': 'a = 1', 'replacement': ''},
  "expect": {'source': b'\n', 'start_byte': 0, 'end_byte': 5, 'original': 'a = 1', 'replacement': ''}},
 {"name": 'span at the end of the source with no final newline', "source": b'a = 1\nb = 2', "plan": {'start_byte': 6, 'end_byte': 11, 'original': 'b = 2', 'replacement': ''},
  "expect": {'source': b'a = 1\n', 'start_byte': 6, 'end_byte': 11, 'original': 'b = 2', 'replacement': ''}},
 {"name": 'replacement empty then bytes from end_byte onward', "source": b'def f():\n    a = 1\n    b = 2\n', "plan": {'start_byte': 13, 'end_byte': 18, 'original': 'a = 1', 'replacement': ''},
  "expect": {'source': b'def f():\n    \n    b = 2\n', 'start_byte': 13, 'end_byte': 18, 'original': 'a = 1', 'replacement': ''}},
 {"name": 'plan original that differs from the source is not checked', "source": b'a = 1\n', "plan": {'start_byte': 0, 'end_byte': 5, 'original': 'zzzzz', 'replacement': 'pass'},
  "expect": {'source': b'pass\n', 'start_byte': 0, 'end_byte': 5, 'original': 'zzzzz', 'replacement': 'pass'}},
]


def probe_splice_removal_preserves():
    """splice_removal returns the bytes before start_byte, the UTF-8 encoding of the replacement, then the bytes from end_byte on, carrying the plan's span, original and replacement, and checks nothing."""
    bad = []
    for case in _CASES:
        before = copy.deepcopy(case["plan"])
        got = splice_removal(source=case["source"], plan=case["plan"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
        if case["plan"] != before:
            bad.append(f"{case['name']}: the plan record changed to {case['plan']!r}")
    return bad


def run():
    messages = probe_splice_removal_preserves()
    if messages:
        print(f"FAIL HTEST-probe [splice_removal_preserves]: {messages}")
    print(f"splice_removal_preserves: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
