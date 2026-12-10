# scenario: splice_removal deletes a sibling statement or alternative arm and keeps the surrounding whitespace
# inherits: hd=python/honest-test/honest-test-removal.hd::splice_removal -> feature=specs/features/honest-test.feature::splice_removal deletes a sibling statement or alternative arm and keeps the surrounding whitespace
"""honest-test conformance: splice_removal deletes siblings and arms and keeps whitespace.

RED probe, written before production code. It imports the real function from the honest_test
package, the declared export, and calls it with data-defined rows. A row states its input in
full and the exact output it must produce. The probe returns failure strings and raises nothing.
The host Python parser and hashlib appear only as test-side controls and oracles; neither is the
function under test.
"""

import ast

from honest_test.removal import splice_removal



_CASES = [
 {"name": 'first sibling statement', "source": b'def f():\n    a = 1\n    b = 2\n', "plan": {'start_byte': 13, 'end_byte': 18, 'original': 'a = 1', 'replacement': ''},
  "expect": {'source': b'def f():\n    \n    b = 2\n', 'start_byte': 13, 'end_byte': 18, 'original': 'a = 1', 'replacement': ''}},
 {"name": 'else arm', "source": b'if x:\n    a = 1\nelse:\n    a = 2\n', "plan": {'start_byte': 16, 'end_byte': 31, 'original': 'else:\n    a = 2', 'replacement': ''},
  "expect": {'source': b'if x:\n    a = 1\n\n', 'start_byte': 16, 'end_byte': 31, 'original': 'else:\n    a = 2', 'replacement': ''}},
 {"name": 'elif arm before a following statement', "source": b'def f(x):\n    if x:\n        return 1\n    elif x < 0:\n        return 2\n    return 3\n', "plan": {'start_byte': 41, 'end_byte': 69, 'original': 'elif x < 0:\n        return 2', 'replacement': ''},
  "expect": {'source': b'def f(x):\n    if x:\n        return 1\n    \n    return 3\n', 'start_byte': 41, 'end_byte': 69, 'original': 'elif x < 0:\n        return 2', 'replacement': ''}},
 {"name": 'control: middle sibling statement', "source": b'def f():\n    a = 1\n    b = 2\n    c = 3\n', "plan": {'start_byte': 23, 'end_byte': 28, 'original': 'b = 2', 'replacement': ''},
  "expect": {'source': b'def f():\n    a = 1\n    \n    c = 3\n', 'start_byte': 23, 'end_byte': 28, 'original': 'b = 2', 'replacement': ''}},
 {"name": 'control: last sibling statement', "source": b'def f():\n    a = 1\n    b = 2\n', "plan": {'start_byte': 23, 'end_byte': 28, 'original': 'b = 2', 'replacement': ''},
  "expect": {'source': b'def f():\n    a = 1\n    \n', 'start_byte': 23, 'end_byte': 28, 'original': 'b = 2', 'replacement': ''}},
 {"name": 'control: elif arm followed by else arm', "source": b'if x:\n    a = 1\nelif y:\n    a = 2\nelse:\n    a = 3\n', "plan": {'start_byte': 16, 'end_byte': 33, 'original': 'elif y:\n    a = 2', 'replacement': ''},
  "expect": {'source': b'if x:\n    a = 1\n\nelse:\n    a = 3\n', 'start_byte': 16, 'end_byte': 33, 'original': 'elif y:\n    a = 2', 'replacement': ''}},
 {"name": 'control: first elif of an elif chain', "source": b'if x:\n    a = 1\nelif y:\n    a = 2\nelif z:\n    a = 3\n', "plan": {'start_byte': 16, 'end_byte': 33, 'original': 'elif y:\n    a = 2', 'replacement': ''},
  "expect": {'source': b'if x:\n    a = 1\n\nelif z:\n    a = 3\n', 'start_byte': 16, 'end_byte': 33, 'original': 'elif y:\n    a = 2', 'replacement': ''}},
 {"name": 'control: last elif of an elif chain', "source": b'if x:\n    a = 1\nelif y:\n    a = 2\nelif z:\n    a = 3\n', "plan": {'start_byte': 34, 'end_byte': 51, 'original': 'elif z:\n    a = 3', 'replacement': ''},
  "expect": {'source': b'if x:\n    a = 1\nelif y:\n    a = 2\n\n', 'start_byte': 34, 'end_byte': 51, 'original': 'elif z:\n    a = 3', 'replacement': ''}},
 {"name": 'control: else arm after an elif', "source": b'if x:\n    a = 1\nelif y:\n    a = 2\nelse:\n    a = 3\n', "plan": {'start_byte': 34, 'end_byte': 49, 'original': 'else:\n    a = 3', 'replacement': ''},
  "expect": {'source': b'if x:\n    a = 1\nelif y:\n    a = 2\n\n', 'start_byte': 34, 'end_byte': 49, 'original': 'else:\n    a = 3', 'replacement': ''}},
]


def probe_splice_removal_siblings_arms():
    """splice_removal deletes the span of a sibling statement or alternative arm, leaving the surrounding whitespace and the preserved indentation on its line, with an empty replacement."""
    bad = []
    for case in _CASES:
        got = splice_removal(source=case["source"], plan=case["plan"])
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
            continue
        try:
            ast.parse(got["source"])
        except SyntaxError:
            bad.append(f"{case['name']}: host parse control, the edited source {got['source']!r} does not parse")
    return bad


def run():
    messages = probe_splice_removal_siblings_arms()
    if messages:
        print(f"FAIL HTEST-probe [splice_removal_siblings_arms]: {messages}")
    print(f"splice_removal_siblings_arms: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
