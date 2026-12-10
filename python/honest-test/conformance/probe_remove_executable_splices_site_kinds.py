# scenario: remove_executable splices each parser-attested removable site kind
# inherits: hd=python/honest-test/honest-test-removal.hd::remove_executable -> feature=specs/features/honest-test.feature::remove_executable splices each parser-attested removable site kind
"""honest-test conformance: remove_executable splices each removable site kind: first, middle and last sibling statements, sole statements, else arms and elif arms.

RED probe, written before production code. It imports the real function from the honest_test
package, the declared export, and calls it with data-defined rows. A row states its input in
full and the exact output it must produce. The probe returns failure strings and raises nothing.
The host Python parser and hashlib appear only as test-side controls and oracles; neither is the
function under test.
"""

import ast
import hashlib

from honest_test import remove_executable


def _sha(source):
    return hashlib.sha256(source).hexdigest()


def _ev(digest, start_byte, end_byte, text, site):
    return {"source_digest": digest, "start_byte": start_byte, "end_byte": end_byte, "text": text, "site": site}

def _line_starts(source):
    starts, at = [], 0
    for line in source.split(b"\n"):
        starts.append(at)
        at += len(line) + 1
    return starts


def _node_span(node, starts):
    return (starts[node.lineno - 1] + node.col_offset, starts[node.end_lineno - 1] + node.end_col_offset)


def _host_sites(source):
    """Every removable site the host Python parser attests in source: (kind, start, end)."""
    tree = ast.parse(source)
    starts = _line_starts(source)
    found = []
    for parent in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            suite = getattr(parent, field, None)
            if not isinstance(suite, list) or not suite or not isinstance(suite[0], ast.stmt):
                continue
            is_elif = field == "orelse" and isinstance(parent, ast.If) and len(suite) == 1 and isinstance(suite[0], ast.If) \
                and source[_node_span(suite[0], starts)[0]:].startswith(b"elif")
            if not is_elif:
                kind = "sole_statement" if len(suite) == 1 else "statement_with_siblings"
                for stmt in suite:
                    s, e = _node_span(stmt, starts)
                    found.append((kind, s, e))
        if isinstance(parent, ast.If) and parent.orelse:
            first = parent.orelse[0]
            fs, _ = _node_span(first, starts)
            if len(parent.orelse) == 1 and isinstance(first, ast.If) and source[fs:].startswith(b"elif"):
                found.append(("alternative_arm", fs, _node_span(first.body[-1], starts)[1]))
            else:
                found.append(("alternative_arm", source.rfind(b"else", 0, fs), _node_span(parent.orelse[-1], starts)[1]))
    return found


def _host_control(source, start, end, site, edited, edited_parses):
    """Host-parse control: the host parser attests this span as this site kind, and the edit parses or not as the row states."""
    bad = []
    if (site, start, end) not in _host_sites(source):
        bad.append(f"host parse does not attest {site} at {start}..{end} in {source!r}")
    try:
        ast.parse(edited)
        parses = True
    except SyntaxError:
        parses = False
    if parses != edited_parses:
        bad.append(f"edited source {edited!r} parses={parses}, the row states parses={edited_parses}")
    return bad


_CASES = [
 {"name": 'first sibling statement', "source": b'def f():\n    a = 1\n    b = 2\n', "start": 13, "end": 18, "text": 'a = 1', "site": 'statement_with_siblings',
  "expect": {'source': b'def f():\n    \n    b = 2\n', 'start_byte': 13, 'end_byte': 18, 'original': 'a = 1', 'replacement': ''}, "edited_parses": True},
 {"name": 'sole statement on its own line', "source": b'if x:\n    return 1\n', "start": 10, "end": 18, "text": 'return 1', "site": 'sole_statement',
  "expect": {'source': b'if x:\n    pass\n', 'start_byte': 10, 'end_byte': 18, 'original': 'return 1', 'replacement': 'pass'}, "edited_parses": True},
 {"name": 'sole statement on the if line', "source": b'if x: return 1\n', "start": 6, "end": 14, "text": 'return 1', "site": 'sole_statement',
  "expect": {'source': b'if x: pass\n', 'start_byte': 6, 'end_byte': 14, 'original': 'return 1', 'replacement': 'pass'}, "edited_parses": True},
 {"name": 'else arm', "source": b'if x:\n    a = 1\nelse:\n    a = 2\n', "start": 16, "end": 31, "text": 'else:\n    a = 2', "site": 'alternative_arm',
  "expect": {'source': b'if x:\n    a = 1\n\n', 'start_byte': 16, 'end_byte': 31, 'original': 'else:\n    a = 2', 'replacement': ''}, "edited_parses": True},
 {"name": 'elif arm before a following statement', "source": b'def f(x):\n    if x:\n        return 1\n    elif x < 0:\n        return 2\n    return 3\n', "start": 41, "end": 69, "text": 'elif x < 0:\n        return 2', "site": 'alternative_arm',
  "expect": {'source': b'def f(x):\n    if x:\n        return 1\n    \n    return 3\n', 'start_byte': 41, 'end_byte': 69, 'original': 'elif x < 0:\n        return 2', 'replacement': ''}, "edited_parses": True},
 {"name": 'control: middle sibling statement', "source": b'def f():\n    a = 1\n    b = 2\n    c = 3\n', "start": 23, "end": 28, "text": 'b = 2', "site": 'statement_with_siblings',
  "expect": {'source': b'def f():\n    a = 1\n    \n    c = 3\n', 'start_byte': 23, 'end_byte': 28, 'original': 'b = 2', 'replacement': ''}, "edited_parses": True},
 {"name": 'control: last sibling statement', "source": b'def f():\n    a = 1\n    b = 2\n', "start": 23, "end": 28, "text": 'b = 2', "site": 'statement_with_siblings',
  "expect": {'source': b'def f():\n    a = 1\n    \n', 'start_byte': 23, 'end_byte': 28, 'original': 'b = 2', 'replacement': ''}, "edited_parses": True},
 {"name": 'control: elif arm followed by else arm', "source": b'if x:\n    a = 1\nelif y:\n    a = 2\nelse:\n    a = 3\n', "start": 16, "end": 33, "text": 'elif y:\n    a = 2', "site": 'alternative_arm',
  "expect": {'source': b'if x:\n    a = 1\n\nelse:\n    a = 3\n', 'start_byte': 16, 'end_byte': 33, 'original': 'elif y:\n    a = 2', 'replacement': ''}, "edited_parses": True},
 {"name": 'control: first elif of an elif chain', "source": b'if x:\n    a = 1\nelif y:\n    a = 2\nelif z:\n    a = 3\n', "start": 16, "end": 33, "text": 'elif y:\n    a = 2', "site": 'alternative_arm',
  "expect": {'source': b'if x:\n    a = 1\n\nelif z:\n    a = 3\n', 'start_byte': 16, 'end_byte': 33, 'original': 'elif y:\n    a = 2', 'replacement': ''}, "edited_parses": True},
 {"name": 'control: last elif of an elif chain', "source": b'if x:\n    a = 1\nelif y:\n    a = 2\nelif z:\n    a = 3\n', "start": 34, "end": 51, "text": 'elif z:\n    a = 3', "site": 'alternative_arm',
  "expect": {'source': b'if x:\n    a = 1\nelif y:\n    a = 2\n\n', 'start_byte': 34, 'end_byte': 51, 'original': 'elif z:\n    a = 3', 'replacement': ''}, "edited_parses": True},
 {"name": 'control: else arm after an elif', "source": b'if x:\n    a = 1\nelif y:\n    a = 2\nelse:\n    a = 3\n', "start": 34, "end": 49, "text": 'else:\n    a = 3', "site": 'alternative_arm',
  "expect": {'source': b'if x:\n    a = 1\nelif y:\n    a = 2\n\n', 'start_byte': 34, 'end_byte': 49, 'original': 'else:\n    a = 3', 'replacement': ''}, "edited_parses": True},
]


def probe_remove_executable_splices_site_kinds():
    """remove_executable returns, for each parser-attested removable site, a RemovedSource holding the edited source, the removed span, the original text and the replacement, with every byte outside the span unchanged."""
    bad = []
    for case in _CASES:
        source, start, end = case["source"], case["start"], case["end"]
        bad.extend(f"{case['name']}: {m}" for m in _host_control(source, start, end, case["site"], case["expect"]["source"], case["edited_parses"]))
        evidence = _ev(_sha(source), start, end, case["text"], case["site"])
        got = remove_executable(source=source, evidence=evidence)
        if got != case["expect"]:
            bad.append(f"{case['name']}: got {got!r}, expected {case['expect']!r}")
            continue
        if got["source"][:start] != source[:start] or got["source"][len(got["source"]) - (len(source) - end):] != source[end:]:
            bad.append(f"{case['name']}: bytes outside the span changed in {got['source']!r}")
    return bad


def run():
    messages = probe_remove_executable_splices_site_kinds()
    if messages:
        print(f"FAIL HTEST-probe [remove_executable_splices_site_kinds]: {messages}")
    print(f"remove_executable_splices_site_kinds: {0 if messages else 1} passed, {1 if messages else 0} failed, 1 total")
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(run())
