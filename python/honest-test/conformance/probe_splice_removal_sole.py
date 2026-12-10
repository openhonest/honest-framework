# scenario: splice_removal leaves pass at a sole statement's own position and indentation
# inherits: hd=python/honest-test/honest-test-removal.hd::splice_removal -> feature=specs/features/honest-test.feature::splice_removal leaves pass at a sole statement's own position and indentation
"""honest-test conformance: splice_removal places pass at the sole statement's position.

RED probe, written before production code. It imports the real function from the honest_test
package, the declared export, and calls it with data-defined rows. A row states its input in
full and the exact output it must produce. The probe returns failure strings and raises nothing.
The host Python parser and hashlib appear only as test-side controls and oracles; neither is the
function under test.
"""

from honest_test.removal import splice_removal



_CASES = [
 {"name": 'indented sole statement becomes an indented pass', "source": b'if x:\n    return 1\n', "plan": {'start_byte': 10, 'end_byte': 18, 'original': 'return 1', 'replacement': 'pass'},
  "expect": {'source': b'if x:\n    pass\n', 'start_byte': 10, 'end_byte': 18, 'original': 'return 1', 'replacement': 'pass'}},
 {"name": 'one-line sole statement becomes pass after the colon', "source": b'if x: return 1\n', "plan": {'start_byte': 6, 'end_byte': 14, 'original': 'return 1', 'replacement': 'pass'},
  "expect": {'source': b'if x: pass\n', 'start_byte': 6, 'end_byte': 14, 'original': 'return 1', 'replacement': 'pass'}},
]


def probe_splice_removal_sole():
    """splice_removal leaves pass at the sole statement's own position and indentation."""
    bad = []
    for case in _CASES:
        got = splice_removal(source=case["source"], plan=case["plan"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
    return bad


def run():
    messages = probe_splice_removal_sole()
    if messages:
        print(f"FAIL HTEST-probe [splice_removal_sole]: {messages}")
    print(f"splice_removal_sole: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
